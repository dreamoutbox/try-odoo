from enum import Enum


class ConsumerHandler(str, Enum):
    """Simulated downstream microservices subscribing to topics."""

    BILLING = "billing"
    INVENTORY = "inventory"
    ANALYTICS = "analytics"

    @classmethod
    def selection(cls):
        """Return Odoo Selection field choices for consumer handlers.

        Example:
            handler = fields.Selection(selection=ConsumerHandler.selection())
        """
        return [
            (cls.BILLING.value, "Billing Service"),
            (cls.INVENTORY.value, "Inventory Service"),
            (cls.ANALYTICS.value, "Analytics Service"),
        ]
