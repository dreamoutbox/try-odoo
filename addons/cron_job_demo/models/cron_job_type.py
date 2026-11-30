from enum import Enum


class CronJobType(str, Enum):
    """Types of background jobs tracked by the Cron Job Demo app."""

    HEARTBEAT = "heartbeat"
    CLEANUP = "cleanup"

    @classmethod
    def selection(cls) -> list[tuple[str, str]]:
        """Return Odoo Selection choices for cron job types.

        Returns:
            list[tuple[str, str]]: Pairs of (stored_value, display_label).

        Example:
            job_type = fields.Selection(selection=CronJobType.selection())
        """
        labels = {
            cls.HEARTBEAT: "Heartbeat",
            cls.CLEANUP: "Log Cleanup",
        }
        return [(member.value, labels[member]) for member in cls]
