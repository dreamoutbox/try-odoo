import json
import logging
import time

from odoo import api, fields, models

from .consumer_group_state import ConsumerGroupState
from .consumer_handler import ConsumerHandler
from .delivery_status import DeliveryStatus
from .event_topic import EventTopic
from .event_type import EventType

_logger = logging.getLogger(__name__)

CONSUMER_CRON_XMLID = "event_stream_demo.ir_cron_consume_event_stream"
MAX_MESSAGES_PER_GROUP_RUN = 50


class EventConsumerGroup(models.Model):
    """Independent Kafka-style consumer group tracking its own topic offset cursor."""

    _name = "event.consumer.group"
    _description = "Event Consumer Group"
    _order = "topic asc, name asc"

    name = fields.Char(
        string="Group Name",
        required=True,
    )
    topic = fields.Selection(
        selection=EventTopic.selection(),
        string="Subscribed Topic",
        required=True,
        default=EventTopic.ORDERS.value,
    )
    handler = fields.Selection(
        selection=ConsumerHandler.selection(),
        string="Handler Service",
        required=True,
    )
    state = fields.Selection(
        selection=ConsumerGroupState.selection(),
        string="State",
        required=True,
        default=ConsumerGroupState.ACTIVE.value,
    )
    last_offset = fields.Integer(
        string="Last Committed Offset",
        default=0,
        readonly=True,
        help="Highest topic offset processed by this consumer group.",
    )
    latest_topic_offset = fields.Integer(
        string="Latest Topic Offset",
        compute="_compute_lag_metrics",
    )
    lag = fields.Integer(
        string="Consumer Lag",
        compute="_compute_lag_metrics",
        help="Number of unconsumed messages remaining in the subscribed topic.",
    )
    processed_count = fields.Integer(
        string="Processed",
        compute="_compute_delivery_stats",
    )
    failed_count = fields.Integer(
        string="Failed (DLQ)",
        compute="_compute_delivery_stats",
    )
    last_consumed_at = fields.Datetime(
        string="Last Consumed At",
        readonly=True,
    )
    delivery_ids = fields.One2many(
        comodel_name="event.consumer.delivery",
        inverse_name="group_id",
        string="Deliveries",
        readonly=True,
    )

    def _compute_lag_metrics(self):
        """Compute latest topic offset and current consumer lag for each group."""
        latest_by_topic = self._fetch_latest_topic_offsets()
        for group in self:
            latest = latest_by_topic.get(group.topic, 0)
            group.latest_topic_offset = latest
            group.lag = max(0, latest - group.last_offset)

    def _fetch_latest_topic_offsets(self):
        """Return a mapping of ``{topic: max_offset}`` across all topics."""
        self.env.cr.execute(
            'SELECT topic, COALESCE(MAX("offset"), 0) FROM event_stream_message GROUP BY topic'
        )
        return dict(self.env.cr.fetchall())

    @api.depends("delivery_ids.status")
    def _compute_delivery_stats(self):
        """Compute processed and failed delivery counts for each consumer group."""
        for group in self:
            statuses = group.delivery_ids.mapped("status")
            group.processed_count = sum(
                1 for status in statuses if status == DeliveryStatus.PROCESSED.value
            )
            group.failed_count = sum(
                1 for status in statuses if status == DeliveryStatus.FAILED.value
            )

    def action_pause(self):
        """Pause consumption for selected groups so lag can accumulate visibly."""
        self.write({"state": ConsumerGroupState.PAUSED.value})
        return {"type": "ir.actions.client", "tag": "soft_reload"}

    def action_resume(self):
        """Resume selected groups and wake the background consumer cron immediately."""
        self.write({"state": ConsumerGroupState.ACTIVE.value})
        self._trigger_consumer_cron()
        return {"type": "ir.actions.client", "tag": "soft_reload"}

    def action_replay_from_start(self):
        """Reset committed offset to 0 so the group replays the entire topic from scratch.

        Demonstrates why an append-only topic log is more powerful than a simple queue.
        """
        self.write(
            {
                "last_offset": 0,
                "state": ConsumerGroupState.ACTIVE.value,
            }
        )
        self._trigger_consumer_cron()
        return {"type": "ir.actions.client", "tag": "soft_reload"}

    def action_consume_now(self):
        """Synchronously drain pending messages for selected groups (or all active groups)."""
        groups = self if self else self.search([("state", "=", ConsumerGroupState.ACTIVE.value)])
        for group in groups:
            if group.state != ConsumerGroupState.ACTIVE.value:
                continue
            group._consume_pending_messages()
        return {"type": "ir.actions.client", "tag": "soft_reload"}

    def action_refresh_groups(self):
        """Reload the consumer groups view."""
        return {"type": "ir.actions.client", "tag": "soft_reload"}

    def _trigger_consumer_cron(self):
        """Wake the background consumer cron via post-commit PostgreSQL NOTIFY."""
        cron = self.env.ref(CONSUMER_CRON_XMLID, raise_if_not_found=False)
        if not cron:
            return
        cron.sudo()._trigger()

    def _cron_consume_all_groups(self):
        """Scheduled action entry point: drain pending events for every active consumer group."""
        active_groups = self.search([("state", "=", ConsumerGroupState.ACTIVE.value)])
        notified_users = {}
        total_processed = 0

        for group in active_groups:
            summary = group._consume_pending_messages()
            if summary["total"] == 0:
                continue
            for user in summary["publishers"]:
                bucket = notified_users.setdefault(
                    user, {"processed": 0, "failed": 0, "groups": set()}
                )
                bucket["processed"] += summary["processed"]
                bucket["failed"] += summary["failed"]
                bucket["groups"].add(group.name)
            total_processed += summary["total"]
            self._commit_worker_progress(total_processed, remaining_count=0)

        for user, stats in notified_users.items():
            self._notify_publisher(user, stats)

    def _commit_worker_progress(self, done_count: int, remaining_count: int = 0) -> None:
        """Commit cron progress only when running inside an active ``ir.cron`` context.

        Args:
            done_count: Cumulative number of messages processed during this cron run.
            remaining_count: Estimated number of remaining messages.
        """
        if not self.env.context.get("ir_cron_progress_id"):
            return
        self.env["ir.cron"]._notify_progress(done=done_count, remaining=remaining_count)
        self.env.cr.commit()

    def _consume_pending_messages(self):
        """Fetch and process messages with ``offset > last_offset`` in strict offset order.

        Returns:
            Dictionary with keys ``total``, ``processed``, ``failed``, and ``publishers``.
        """
        self.ensure_one()
        messages = self.env["event.stream.message"].search(
            [
                ("topic", "=", self.topic),
                ("offset", ">", self.last_offset),
            ],
            order="offset asc",
            limit=MAX_MESSAGES_PER_GROUP_RUN,
        )
        processed = 0
        failed = 0
        publishers = self.env["res.users"]

        for message in messages:
            delivery = self.process_single_message(message)
            self.write(
                {
                    "last_offset": message.offset,
                    "last_consumed_at": fields.Datetime.now(),
                }
            )
            if delivery.status == DeliveryStatus.PROCESSED.value:
                processed += 1
            elif delivery.status == DeliveryStatus.FAILED.value:
                failed += 1
            if message.published_by_id:
                publishers |= message.published_by_id

        return {
            "total": len(messages),
            "processed": processed,
            "failed": failed,
            "publishers": publishers,
        }

    def process_single_message(self, message):
        """Execute this consumer group's handler for one event and log the delivery result.

        Errors are caught and recorded as ``failed`` (Dead Letter) so a poison message
        does not crash other consumer groups or stall the topic permanently.

        Args:
            message: ``event.stream.message`` record to process.

        Returns:
            Created ``event.consumer.delivery`` audit record.
        """
        self.ensure_one()
        started_at = time.monotonic()
        status = DeliveryStatus.PROCESSED.value
        result_message = ""
        error_message = False

        try:
            payload = self._parse_payload(message)
            status, result_message = self._dispatch_handler(message, payload)
        except Exception as exc:
            status = DeliveryStatus.FAILED.value
            error_message = str(exc)
            result_message = "Sent to Dead Letter Log"
            _logger.warning(
                "Consumer group %s failed on topic=%s offset=%s: %s",
                self.name,
                message.topic,
                message.offset,
                exc,
            )

        duration_ms = int((time.monotonic() - started_at) * 1000)
        return self.env["event.consumer.delivery"].create(
            {
                "group_id": self.id,
                "message_id": message.id,
                "status": status,
                "result_message": result_message,
                "error_message": error_message,
                "duration_ms": duration_ms,
                "processed_at": fields.Datetime.now(),
            }
        )

    def _parse_payload(self, message):
        """Parse a message's JSON payload into a dictionary.

        Args:
            message: ``event.stream.message`` record.

        Returns:
            Parsed JSON dict.
        """
        raw_payload = message.payload_json or "{}"
        parsed = json.loads(raw_payload)
        if not isinstance(parsed, dict):
            raise ValueError("Event payload must be a JSON object.")
        return parsed

    def _dispatch_handler(self, message, payload):
        """Route an event to the configured downstream service handler.

        Args:
            message: ``event.stream.message`` record.
            payload: Parsed JSON dictionary.

        Returns:
            Tuple of ``(DeliveryStatus.value, human_readable_result)``.
        """
        if payload.get("simulate_fail_handler") == self.handler:
            reason = payload.get("failure_reason") or "Simulated downstream error"
            raise RuntimeError(reason)

        order_ref = payload.get("order_ref") or message.partition_key
        if self.handler == ConsumerHandler.BILLING.value:
            return self._handle_billing(message.event_type, order_ref, payload)
        if self.handler == ConsumerHandler.INVENTORY.value:
            return self._handle_inventory(message.event_type, order_ref, payload)
        if self.handler == ConsumerHandler.ANALYTICS.value:
            return self._handle_analytics(message.event_type, order_ref)
        raise ValueError(f"Unsupported consumer handler: {self.handler}")

    def _handle_billing(self, event_type, order_ref, payload):
        """Handle billing-relevant order events and skip unrelated ones."""
        amount = payload.get("amount", 0)
        if event_type == EventType.ORDER_PLACED.value:
            return DeliveryStatus.PROCESSED.value, f"Charged {amount} for {order_ref}"
        if event_type == EventType.ORDER_REFUNDED.value:
            return DeliveryStatus.PROCESSED.value, f"Refunded {amount} for {order_ref}"
        return DeliveryStatus.SKIPPED.value, f"Ignored {event_type} in billing"

    def _handle_inventory(self, event_type, order_ref, payload):
        """Handle stock reservation and release events and skip unrelated ones."""
        items = payload.get("items", 0)
        if event_type == EventType.ORDER_PLACED.value:
            return DeliveryStatus.PROCESSED.value, f"Reserved {items} item(s) for {order_ref}"
        if event_type == EventType.ORDER_CANCELLED.value:
            return DeliveryStatus.PROCESSED.value, f"Released {items} item(s) for {order_ref}"
        return DeliveryStatus.SKIPPED.value, f"Ignored {event_type} in inventory"

    def _handle_analytics(self, event_type, order_ref):
        """Record every event type for audit and funnel metrics."""
        return DeliveryStatus.PROCESSED.value, f"Tracked {event_type} for {order_ref}"

    def _notify_publisher(self, user, stats):
        """Push a live toast notification to the user who published the consumed events.

        Args:
            user: ``res.users`` record that originally published the event(s).
            stats: Dict with ``processed``, ``failed``, and ``groups`` summary.
        """
        group_names = ", ".join(sorted(stats["groups"]))
        notif_type = "warning" if stats["failed"] else "success"
        message = (
            f"Groups [{group_names}] processed {stats['processed']} event(s)"
            f" ({stats['failed']} failed)."
        )
        user.sudo()._bus_send(
            "simple_notification",
            {
                "title": "Event Stream Consumed",
                "message": message,
                "type": notif_type,
                "sticky": False,
            },
        )
