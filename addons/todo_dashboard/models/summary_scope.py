from enum import Enum


class SummaryScope(str, Enum):
    """Filter presets used when querying todo.task records."""

    ALL = "all"
    OPEN_ONLY = "open_only"
    HIGH_PRIORITY = "high_priority"

    @classmethod
    def selection(cls) -> list[tuple[str, str]]:
        """Return Odoo Selection choices for summary query scopes.

        Returns:
            list[tuple[str, str]]: Pairs of (stored_value, display_label).

        Example:
            scope = fields.Selection(selection=SummaryScope.selection())
        """
        labels = {
            cls.ALL: "All Tasks",
            cls.OPEN_ONLY: "Open Tasks Only",
            cls.HIGH_PRIORITY: "High Priority Tasks",
        }
        return [(member.value, labels[member]) for member in cls]
