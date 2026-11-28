from enum import Enum


class TodoState(str, Enum):
    """Lifecycle states for a todo task."""

    TODO = "todo"
    IN_PROGRESS = "in_progress"
    DONE = "done"

    @classmethod
    def selection(cls) -> list[tuple[str, str]]:
        """Return Odoo Selection field choices for todo states.

        Returns:
            list[tuple[str, str]]: Pairs of (stored_value, display_label).

        Example:
            state = fields.Selection(selection=TodoState.selection())
        """
        labels = {
            cls.TODO: "To Do",
            cls.IN_PROGRESS: "In Progress",
            cls.DONE: "Done",
        }
        return [(member.value, labels[member]) for member in cls]
