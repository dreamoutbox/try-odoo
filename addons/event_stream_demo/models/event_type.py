from enum import Enum


class EventType(str, Enum):
    """Domain event types emitted by producers onto a topic."""

    ORDER_PLACED = "order.placed"
    ORDER_CANCELLED = "order.cancelled"
    ORDER_REFUNDED = "order.refunded"

    @classmethod
    def selection(cls):
        """Return Odoo Selection field choices for event types.

        Example:
            event_type = fields.Selection(selection=EventType.selection())
        """
        return [
            (cls.ORDER_PLACED.value, "order.placed"),
            (cls.ORDER_CANCELLED.value, "order.cancelled"),
            (cls.ORDER_REFUNDED.value, "order.refunded"),
        ]
