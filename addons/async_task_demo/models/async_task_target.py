from enum import Enum


class AsyncTaskTarget(str, Enum):
    """Execution backend used to simulate slow or failing external calls."""

    HTTPBIN_DELAY = "httpbin_delay"
    HTTPBIN_ERROR_503 = "httpbin_error_503"
    FLAKY_RETRY_DEMO = "flaky_retry_demo"
    LOCAL_SLEEP = "local_sleep"

    @classmethod
    def selection(cls) -> list[tuple[str, str]]:
        """Return Odoo Selection tuples for target execution backends.

        Example:
            fields.Selection(selection=AsyncTaskTarget.selection())
        """
        return [
            (cls.HTTPBIN_DELAY.value, "HTTPBin Delay API (https://httpbin.org/delay/N)"),
            (cls.HTTPBIN_ERROR_503.value, "HTTPBin 503 Error (always fails)"),
            (cls.FLAKY_RETRY_DEMO.value, "Flaky API (fails twice with 503, succeeds on 3rd try)"),
            (cls.LOCAL_SLEEP.value, "Local Simulated Wait (offline sleep)"),
        ]
