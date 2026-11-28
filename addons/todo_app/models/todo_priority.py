from enum import Enum


class TodoPriority(str, Enum):
    """Priority levels for a todo task."""

    LOW = "0"
    NORMAL = "1"
    HIGH = "2"

    @classmethod
    def selection(cls) -> list[tuple[str, str]]:
        """Return Odoo Selection field choices for task priorities.

        Returns:
            list[tuple[str, str]]: Pairs of (stored_value, display_label).

        Example:
            priority = fields.Selection(selection=TodoPriority.selection())
        """
        labels = {
            cls.LOW: "Low",
            cls.NORMAL: "Normal",
            cls.HIGH: "High",
        }
        return [(member.value, labels[member]) for member in cls]
