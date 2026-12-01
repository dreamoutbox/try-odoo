from enum import Enum


class EventTopic(str, Enum):
    """Append-only event stream topics available in the demo broker."""

    ORDERS = "orders"
    INVENTORY = "inventory"

    @classmethod
    def selection(cls):
        """Return Odoo Selection field choices for event topics.

        Example:
            topic = fields.Selection(selection=EventTopic.selection())
        """
        return [
            (cls.ORDERS.value, "orders"),
            (cls.INVENTORY.value, "inventory"),
        ]
