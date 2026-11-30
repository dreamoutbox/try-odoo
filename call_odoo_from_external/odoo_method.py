from enum import StrEnum


class OdooMethod(StrEnum):
    """Public Odoo model methods invoked over POST /json/2/<model>/<method>."""

    CREATE = "create"
    SEARCH_READ = "search_read"
    READ = "read"
    WRITE = "write"
    UNLINK = "unlink"
    ACTION_START = "action_start"
    ACTION_MARK_DONE = "action_mark_done"
