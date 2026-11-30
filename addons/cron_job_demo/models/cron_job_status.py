from enum import Enum


class CronJobStatus(str, Enum):
    """Execution outcome of a cron job run."""

    SUCCESS = "success"
    FAILED = "failed"

    @classmethod
    def selection(cls) -> list[tuple[str, str]]:
        """Return Odoo Selection choices for execution status.

        Returns:
            list[tuple[str, str]]: Pairs of (stored_value, display_label).

        Example:
            status = fields.Selection(selection=CronJobStatus.selection())
        """
        labels = {
            cls.SUCCESS: "Success",
            cls.FAILED: "Failed",
        }
        return [(member.value, labels[member]) for member in cls]
