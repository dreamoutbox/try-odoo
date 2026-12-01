from enum import Enum


class ConsumerGroupState(str, Enum):
    """Operational state of an independent consumer group."""

    ACTIVE = "active"
    PAUSED = "paused"

    @classmethod
    def selection(cls):
        """Return Odoo Selection field choices for consumer group states.

        Example:
            state = fields.Selection(selection=ConsumerGroupState.selection())
        """
        return [
            (cls.ACTIVE.value, "Active"),
            (cls.PAUSED.value, "Paused"),
        ]
