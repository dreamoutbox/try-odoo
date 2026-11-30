from enum import Enum


class CronTriggerSource(str, Enum):
    """Indicates whether a job run was triggered by ir.cron or manually."""

    SCHEDULED = "scheduled"
    MANUAL = "manual"

    @classmethod
    def selection(cls) -> list[tuple[str, str]]:
        """Return Odoo Selection choices for trigger sources.

        Returns:
            list[tuple[str, str]]: Pairs of (stored_value, display_label).

        Example:
            trigger_source = fields.Selection(selection=CronTriggerSource.selection())
        """
        labels = {
            cls.SCHEDULED: "Scheduled (ir.cron)",
            cls.MANUAL: "Manual",
        }
        return [(member.value, labels[member]) for member in cls]
