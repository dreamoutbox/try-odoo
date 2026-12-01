import json

from odoo import fields, models
from odoo.exceptions import UserError

from .delivery_status import DeliveryStatus


class EventConsumerDelivery(models.Model):
    """Audit and Dead Letter log recording each consumer group's attempt on a message."""

    _name = "event.consumer.delivery"
    _description = "Event Consumer Delivery"
    _order = "processed_at desc, id desc"

    group_id = fields.Many2one(
        comodel_name="event.consumer.group",
        string="Consumer Group",
        required=True,
        ondelete="cascade",
        index=True,
    )
    message_id = fields.Many2one(
        comodel_name="event.stream.message",
        string="Event Message",
        required=True,
        ondelete="cascade",
        index=True,
    )
    topic = fields.Selection(
        related="message_id.topic",
        string="Topic",
        store=True,
        readonly=True,
    )
    offset = fields.Integer(
        related="message_id.offset",
        string="Offset",
        store=True,
        readonly=True,
    )
    event_type = fields.Selection(
        related="message_id.event_type",
        string="Event Type",
        store=True,
        readonly=True,
    )
    status = fields.Selection(
        selection=DeliveryStatus.selection(),
        string="Status",
        required=True,
        index=True,
    )
    result_message = fields.Char(
        string="Result",
        readonly=True,
    )
    error_message = fields.Text(
        string="Error Details",
        readonly=True,
    )
    duration_ms = fields.Integer(
        string="Duration (ms)",
        readonly=True,
    )
    processed_at = fields.Datetime(
        string="Processed At",
        default=fields.Datetime.now,
        readonly=True,
    )

    def action_redrive_failed(self):
        """Re-execute a failed (Dead Letter) delivery after stripping simulated failure flags.

        In production, DLQ redrive re-submits a failed message after the bug or
        downstream outage is fixed.
        """
        for delivery in self:
            if delivery.status != DeliveryStatus.FAILED.value:
                raise UserError("Only failed (DLQ) deliveries can be redriven.")
            self._clear_simulated_failure(delivery.message_id)
            delivery.group_id.process_single_message(delivery.message_id)
        return {"type": "ir.actions.client", "tag": "soft_reload"}

    def _clear_simulated_failure(self, message):
        """Remove ``simulate_fail_handler`` from a demo poison payload so redrive succeeds."""
        try:
            payload = json.loads(message.payload_json or "{}")
        except json.JSONDecodeError:
            return
        if not isinstance(payload, dict) or "simulate_fail_handler" not in payload:
            return
        payload.pop("simulate_fail_handler", None)
        payload.pop("failure_reason", None)
        message.write({"payload_json": json.dumps(payload, indent=2, sort_keys=True)})

    def action_refresh_deliveries(self):
        """Reload the delivery log view."""
        return {"type": "ir.actions.client", "tag": "soft_reload"}
