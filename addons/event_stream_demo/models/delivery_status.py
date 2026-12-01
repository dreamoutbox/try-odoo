from enum import Enum


class DeliveryStatus(str, Enum):
    """Outcome of a single consumer group processing a single event."""

    PROCESSED = "processed"
    SKIPPED = "skipped"
    FAILED = "failed"

    @classmethod
    def selection(cls):
        """Return Odoo Selection field choices for delivery outcomes.

        Example:
            status = fields.Selection(selection=DeliveryStatus.selection())
        """
        return [
            (cls.PROCESSED.value, "Processed"),
            (cls.SKIPPED.value, "Skipped"),
            (cls.FAILED.value, "Failed (DLQ)"),
        ]
