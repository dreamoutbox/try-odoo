import json
import logging

from odoo import api, fields, models

from .consumer_handler import ConsumerHandler
from .event_topic import EventTopic
from .event_type import EventType

_logger = logging.getLogger(__name__)

CONSUMER_CRON_XMLID = "event_stream_demo.ir_cron_consume_event_stream"
SAMPLE_ORDER_AMOUNT = 149.50
SAMPLE_ORDER_ITEMS = 3


class EventStreamMessage(models.Model):
    """Append-only topic log representing Kafka-style immutable event messages."""

    _name = "event.stream.message"
    _description = "Event Stream Message"
    _order = "offset desc, id desc"

    topic = fields.Selection(
        selection=EventTopic.selection(),
        string="Topic",
        required=True,
        default=EventTopic.ORDERS.value,
        index=True,
    )
    offset = fields.Integer(
        string="Offset",
        readonly=True,
        copy=False,
        index=True,
        help="Monotonically increasing sequence number within a topic.",
    )
    partition_key = fields.Char(
        string="Partition Key",
        required=True,
        default="CUST-001",
        help="Entity key (e.g. customer or order ref) used to preserve ordering per entity.",
    )
    event_type = fields.Selection(
        selection=EventType.selection(),
        string="Event Type",
        required=True,
        default=EventType.ORDER_PLACED.value,
    )
    payload_json = fields.Text(
        string="Payload (JSON)",
        required=True,
        default="{}",
    )
    published_at = fields.Datetime(
        string="Published At",
        default=fields.Datetime.now,
        readonly=True,
    )
    published_by_id = fields.Many2one(
        comodel_name="res.users",
        string="Published By",
        default=lambda self: self.env.user,
        readonly=True,
    )
    delivery_ids = fields.One2many(
        comodel_name="event.consumer.delivery",
        inverse_name="message_id",
        string="Consumer Deliveries",
        readonly=True,
    )
    delivery_count = fields.Integer(
        string="Deliveries",
        compute="_compute_delivery_count",
    )

    @api.depends("delivery_ids")
    def _compute_delivery_count(self):
        """Compute total consumer delivery attempts recorded for each message.

        Example:
            msg.delivery_count  # -> 3 when 3 consumer groups processed it
        """
        for record in self:
            record.delivery_count = len(record.delivery_ids)

    @api.model_create_multi
    def create(self, vals_list):
        """Assign strictly monotonic per-topic offsets on creation and wake consumers.

        Uses a PostgreSQL transaction-scoped advisory lock keyed by topic so
        concurrent producers cannot collide on the same offset.

        Args:
            vals_list: List of field dictionaries for new event rows.

        Returns:
            Newly created ``event.stream.message`` recordset.
        """
        next_offsets = {}
        for vals in vals_list:
            topic = vals.get("topic") or EventTopic.ORDERS.value
            if topic not in next_offsets:
                next_offsets[topic] = self._allocate_starting_offset(topic)
            vals["offset"] = next_offsets[topic]
            next_offsets[topic] += 1

        records = super().create(vals_list)
        if not self.env.context.get("skip_consumer_trigger"):
            self._trigger_consumer_cron()
        return records

    def _allocate_starting_offset(self, topic):
        """Acquire a per-topic advisory lock and return the next available offset.

        Args:
            topic: Topic name string (value from ``EventTopic``).

        Returns:
            Next integer offset (starting at 1 for an empty topic).
        """
        # Transaction-scoped lock prevents duplicate offsets under concurrent HTTP requests.
        self.env.cr.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s))",
            (f"event_stream_topic:{topic}",),
        )
        self.env.cr.execute(
            "SELECT COALESCE(MAX(\"offset\"), 0) + 1 FROM event_stream_message WHERE topic = %s",
            (topic,),
        )
        return self.env.cr.fetchone()[0]

    def publish_event(
        self,
        topic,
        event_type,
        partition_key,
        payload,
        trigger_consumers=True,
    ):
        """Append an event to a topic inside the caller's DB transaction (Outbox pattern).

        Args:
            topic: ``EventTopic`` member or topic string value.
            event_type: ``EventType`` member or event type string value.
            partition_key: Logical ordering key such as customer or order code.
            payload: JSON-serializable dictionary describing the domain event.
            trigger_consumers: When True, wakes the background consumer cron post-commit.

        Returns:
            Created ``event.stream.message`` record.

        Example:
            env["event.stream.message"].publish_event(
                EventTopic.ORDERS,
                EventType.ORDER_PLACED,
                "CUST-001",
                {"order_ref": "ORD-0001", "amount": 99.0, "items": 2},
            )
        """
        topic_value = topic.value if isinstance(topic, EventTopic) else topic
        event_value = event_type.value if isinstance(event_type, EventType) else event_type
        formatted_payload = json.dumps(payload, indent=2, sort_keys=True)
        model = self if trigger_consumers else self.with_context(skip_consumer_trigger=True)
        return model.create(
            {
                "topic": topic_value,
                "event_type": event_value,
                "partition_key": partition_key,
                "payload_json": formatted_payload,
            }
        )

    def _trigger_consumer_cron(self):
        """Wake the background consumer cron via post-commit PostgreSQL NOTIFY."""
        cron = self.env.ref(CONSUMER_CRON_XMLID, raise_if_not_found=False)
        if not cron:
            _logger.warning("Consumer cron %s not found; skipping trigger.", CONSUMER_CRON_XMLID)
            return
        cron.sudo()._trigger()

    def _next_sample_order_ref(self):
        """Generate a human-readable sequential sample order reference."""
        count = self.search_count([("topic", "=", EventTopic.ORDERS.value)]) + 1
        return f"ORD-{count:04d}"

    def _build_publish_reload_action(self, message):
        """Return a soft_reload client action after publishing from a UI button."""
        return {
            "type": "ir.actions.client",
            "tag": "soft_reload",
        }

    def action_publish_order_placed(self):
        """UI button: publish a sample ``order.placed`` event onto the ``orders`` topic.

        Example:
            Bound to list header ``<button type="object" name="action_publish_order_placed"/>``.
        """
        order_ref = self._next_sample_order_ref()
        message = self.publish_event(
            topic=EventTopic.ORDERS,
            event_type=EventType.ORDER_PLACED,
            partition_key="CUST-001",
            payload={
                "order_ref": order_ref,
                "customer": "CUST-001",
                "amount": SAMPLE_ORDER_AMOUNT,
                "items": SAMPLE_ORDER_ITEMS,
            },
        )
        return self._build_publish_reload_action(message)

    def action_publish_order_cancelled(self):
        """UI button: publish a sample ``order.cancelled`` event onto the ``orders`` topic.

        Example:
            Bound to list header ``<button type="object" name="action_publish_order_cancelled"/>``.
        """
        order_ref = self._next_sample_order_ref()
        message = self.publish_event(
            topic=EventTopic.ORDERS,
            event_type=EventType.ORDER_CANCELLED,
            partition_key="CUST-002",
            payload={
                "order_ref": order_ref,
                "customer": "CUST-002",
                "items": SAMPLE_ORDER_ITEMS,
                "reason": "Customer requested cancellation",
            },
        )
        return self._build_publish_reload_action(message)

    def action_publish_poison_event(self):
        """UI button: publish an event that fails in Billing Service to demo DLQ isolation.

        Inventory Service and Analytics Service still process this event normally,
        demonstrating independent failure isolation across consumer groups.
        """
        order_ref = self._next_sample_order_ref()
        message = self.publish_event(
            topic=EventTopic.ORDERS,
            event_type=EventType.ORDER_PLACED,
            partition_key="CUST-ERR",
            payload={
                "order_ref": order_ref,
                "customer": "CUST-ERR",
                "amount": SAMPLE_ORDER_AMOUNT,
                "items": 1,
                "simulate_fail_handler": ConsumerHandler.BILLING.value,
                "failure_reason": "Payment gateway declined card (502)",
            },
        )
        return self._build_publish_reload_action(message)

    def action_refresh_stream(self):
        """UI button: reload the active view without navigating away."""
        return {
            "type": "ir.actions.client",
            "tag": "soft_reload",
        }
