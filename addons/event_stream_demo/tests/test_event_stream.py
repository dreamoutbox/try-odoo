from odoo.tests.common import TransactionCase, tagged

from ..models.consumer_group_state import ConsumerGroupState
from ..models.consumer_handler import ConsumerHandler
from ..models.delivery_status import DeliveryStatus
from ..models.event_topic import EventTopic
from ..models.event_type import EventType


@tagged("post_install", "-at_install")
class TestEventStream(TransactionCase):
    """Tests for Kafka-like producer, consumer groups, lag, replay, and DLQ redrive."""

    def setUp(self):
        super().setUp()
        self.Message = self.env["event.stream.message"]
        self.Group = self.env["event.consumer.group"]
        self.Delivery = self.env["event.consumer.delivery"]

        self.billing_group = self.env.ref("event_stream_demo.consumer_group_billing")
        self.inventory_group = self.env.ref("event_stream_demo.consumer_group_inventory")
        self.analytics_group = self.env.ref("event_stream_demo.consumer_group_analytics")

    def test_monotonic_offsets_per_topic(self):
        """Each topic assigns strictly increasing offsets independent of other topics."""
        existing_orders = self.Message.search([("topic", "=", EventTopic.ORDERS.value)], order="offset desc", limit=1)
        base_orders_offset = existing_orders.offset if existing_orders else 0

        msg1 = self.Message.publish_event(
            EventTopic.ORDERS,
            EventType.ORDER_PLACED,
            "CUST-100",
            {"order_ref": "ORD-T1", "amount": 50.0, "items": 1},
            trigger_consumers=False,
        )
        msg2 = self.Message.publish_event(
            EventTopic.ORDERS,
            EventType.ORDER_CANCELLED,
            "CUST-100",
            {"order_ref": "ORD-T1", "items": 1},
            trigger_consumers=False,
        )
        inv_msg = self.Message.publish_event(
            EventTopic.INVENTORY,
            EventType.ORDER_PLACED,
            "SKU-01",
            {"sku": "SKU-01", "qty": 5},
            trigger_consumers=False,
        )

        self.assertEqual(msg1.offset, base_orders_offset + 1)
        self.assertEqual(msg2.offset, base_orders_offset + 2)
        self.assertGreaterEqual(inv_msg.offset, 1)

    def test_fan_out_and_event_filtering_across_consumer_groups(self):
        """Multiple consumer groups independently consume the same topic events."""
        placed = self.Message.publish_event(
            EventTopic.ORDERS,
            EventType.ORDER_PLACED,
            "CUST-200",
            {"order_ref": "ORD-FAN1", "amount": 120.0, "items": 2},
            trigger_consumers=False,
        )
        cancelled = self.Message.publish_event(
            EventTopic.ORDERS,
            EventType.ORDER_CANCELLED,
            "CUST-200",
            {"order_ref": "ORD-FAN1", "items": 2},
            trigger_consumers=False,
        )

        self.Group._cron_consume_all_groups()

        self.assertEqual(self.billing_group.last_offset, cancelled.offset)
        self.assertEqual(self.inventory_group.last_offset, cancelled.offset)
        self.assertEqual(self.analytics_group.last_offset, cancelled.offset)

        billing_cancel = self.Delivery.search(
            [("group_id", "=", self.billing_group.id), ("message_id", "=", cancelled.id)]
        )
        inventory_cancel = self.Delivery.search(
            [("group_id", "=", self.inventory_group.id), ("message_id", "=", cancelled.id)]
        )
        analytics_placed = self.Delivery.search(
            [("group_id", "=", self.analytics_group.id), ("message_id", "=", placed.id)]
        )

        self.assertEqual(billing_cancel.status, DeliveryStatus.SKIPPED.value)
        self.assertEqual(inventory_cancel.status, DeliveryStatus.PROCESSED.value)
        self.assertEqual(analytics_placed.status, DeliveryStatus.PROCESSED.value)

    def test_pause_accumulates_lag_and_resume_catches_up(self):
        """Pausing one consumer group accumulates lag without blocking sibling groups."""
        self.Group._cron_consume_all_groups()
        self.analytics_group.action_pause()
        self.assertEqual(self.analytics_group.state, ConsumerGroupState.PAUSED.value)

        self.Message.publish_event(
            EventTopic.ORDERS,
            EventType.ORDER_PLACED,
            "CUST-300",
            {"order_ref": "ORD-LAG1", "amount": 40.0, "items": 1},
            trigger_consumers=False,
        )
        last_msg = self.Message.publish_event(
            EventTopic.ORDERS,
            EventType.ORDER_PLACED,
            "CUST-300",
            {"order_ref": "ORD-LAG2", "amount": 60.0, "items": 2},
            trigger_consumers=False,
        )

        self.Group._cron_consume_all_groups()

        self.billing_group.invalidate_recordset(["lag", "latest_topic_offset"])
        self.analytics_group.invalidate_recordset(["lag", "latest_topic_offset"])
        self.assertEqual(self.billing_group.lag, 0)
        self.assertEqual(self.analytics_group.lag, 2)

        self.analytics_group.action_resume()
        self.Group._cron_consume_all_groups()
        self.analytics_group.invalidate_recordset(["lag", "latest_topic_offset"])
        self.assertEqual(self.analytics_group.last_offset, last_msg.offset)
        self.assertEqual(self.analytics_group.lag, 0)

    def test_replay_from_offset_zero(self):
        """Replay resets a single group's offset to 0 without disturbing sibling groups."""
        msg = self.Message.publish_event(
            EventTopic.ORDERS,
            EventType.ORDER_PLACED,
            "CUST-400",
            {"order_ref": "ORD-REP1", "amount": 75.0, "items": 1},
            trigger_consumers=False,
        )
        self.Group._cron_consume_all_groups()
        billing_offset_before = self.billing_group.last_offset
        analytics_deliveries_before = self.Delivery.search_count(
            [("group_id", "=", self.analytics_group.id), ("message_id", "=", msg.id)]
        )

        self.analytics_group.action_replay_from_start()
        self.assertEqual(self.analytics_group.last_offset, 0)
        self.assertEqual(self.billing_group.last_offset, billing_offset_before)

        self.Group._cron_consume_all_groups()
        analytics_deliveries_after = self.Delivery.search_count(
            [("group_id", "=", self.analytics_group.id), ("message_id", "=", msg.id)]
        )
        self.assertEqual(analytics_deliveries_after, analytics_deliveries_before + 1)

    def test_poison_event_isolation_and_dlq_redrive(self):
        """A failure in Billing logs a DLQ entry while Inventory and Analytics still succeed."""
        poison = self.Message.publish_event(
            EventTopic.ORDERS,
            EventType.ORDER_PLACED,
            "CUST-ERR",
            {
                "order_ref": "ORD-POISON",
                "amount": 99.0,
                "items": 1,
                "simulate_fail_handler": ConsumerHandler.BILLING.value,
                "failure_reason": "Gateway timeout",
            },
            trigger_consumers=False,
        )

        self.Group._cron_consume_all_groups()

        billing_dlq = self.Delivery.search(
            [("group_id", "=", self.billing_group.id), ("message_id", "=", poison.id)],
            limit=1,
        )
        inventory_ok = self.Delivery.search(
            [("group_id", "=", self.inventory_group.id), ("message_id", "=", poison.id)],
            limit=1,
        )
        analytics_ok = self.Delivery.search(
            [("group_id", "=", self.analytics_group.id), ("message_id", "=", poison.id)],
            limit=1,
        )

        self.assertEqual(billing_dlq.status, DeliveryStatus.FAILED.value)
        self.assertIn("Gateway timeout", billing_dlq.error_message)
        self.assertEqual(inventory_ok.status, DeliveryStatus.PROCESSED.value)
        self.assertEqual(analytics_ok.status, DeliveryStatus.PROCESSED.value)

        billing_dlq.action_redrive_failed()
        redriven = self.Delivery.search(
            [
                ("group_id", "=", self.billing_group.id),
                ("message_id", "=", poison.id),
                ("status", "=", DeliveryStatus.PROCESSED.value),
            ]
        )
        self.assertEqual(len(redriven), 1)

    def test_ui_object_button_actions_return_soft_reload(self):
        """List/form button handlers work on empty recordsets without @api.model TypeError."""
        for action in (
            self.Message.action_publish_order_placed(),
            self.Message.action_publish_order_cancelled(),
            self.Message.action_publish_poison_event(),
            self.Message.action_refresh_stream(),
            self.Group.action_consume_now(),
            self.Group.action_refresh_groups(),
            self.Delivery.action_refresh_deliveries(),
        ):
            self.assertEqual(action.get("tag"), "soft_reload")

    def test_app_root_menu_is_visible(self):
        """Event Stream root app menu is visible to internal users."""
        root_menu = self.env.ref("event_stream_demo.menu_event_stream_root")
        visible_ids = self.env["ir.ui.menu"]._visible_menu_ids()
        self.assertIn(root_menu.id, visible_ids)
