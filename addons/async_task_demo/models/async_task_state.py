from enum import Enum


class AsyncTaskState(str, Enum):
    """Lifecycle states of a background async task."""

    DRAFT = "draft"
    QUEUED = "queued"
    RUNNING = "running"
    RETRY_WAIT = "retry_wait"
    DONE = "done"
    FAILED = "failed"

    @classmethod
    def selection(cls) -> list[tuple[str, str]]:
        """Return Odoo Selection tuples for lifecycle states.

        Example:
            fields.Selection(selection=AsyncTaskState.selection())
        """
        return [
            (cls.DRAFT.value, "Draft"),
            (cls.QUEUED.value, "Queued"),
            (cls.RUNNING.value, "Running"),
            (cls.RETRY_WAIT.value, "Waiting Retry"),
            (cls.DONE.value, "Done"),
            (cls.FAILED.value, "Failed"),
        ]
