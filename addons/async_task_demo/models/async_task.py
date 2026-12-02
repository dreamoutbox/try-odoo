from datetime import timedelta
import time

import requests

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

from .async_task_state import AsyncTaskState
from .async_task_target import AsyncTaskTarget

DEFAULT_WAIT_SECONDS = 5
MIN_WAIT_SECONDS = 1
MAX_HTTPBIN_WAIT_SECONDS = 10
MAX_LOCAL_WAIT_SECONDS = 60
DEFAULT_MAX_RETRIES = 2
MAX_ALLOWED_RETRIES = 10
DEFAULT_RETRY_DELAY_SECONDS = 15
MIN_RETRY_DELAY_SECONDS = 5
MAX_RETRY_DELAY_SECONDS = 3600
FLAKY_FAIL_ATTEMPTS = 2
FLAKY_SUCCESS_WAIT_SECONDS = 2
HTTP_EXTRA_TIMEOUT_SECONDS = 10
RESPONSE_PREVIEW_LIMIT = 2000
DEFAULT_BATCH_SIZE = 10
HTTPBIN_DELAY_URL_TEMPLATE = "https://httpbin.org/delay/{seconds}"
HTTPBIN_STATUS_503_URL = "https://httpbin.org/status/503"
CRON_XML_ID = "async_task_demo.ir_cron_process_async_tasks"


class AsyncTask(models.Model):
    """Demonstrates non-blocking background jobs with retries via ir.cron and bus.bus."""

    _name = "async.task"
    _description = "Background Async Task"
    _order = "create_date desc, id desc"

    name = fields.Char(
        string="Task Name",
        required=True,
        default="Call HTTPBin Delay API",
    )
    target_type = fields.Selection(
        selection=AsyncTaskTarget.selection(),
        string="Target",
        required=True,
        default=AsyncTaskTarget.HTTPBIN_DELAY.value,
    )
    wait_seconds = fields.Integer(
        string="Wait (Seconds)",
        required=True,
        default=DEFAULT_WAIT_SECONDS,
        help="How long the simulated external work should wait before finishing.",
    )
    request_url = fields.Char(
        string="Endpoint / Mode",
        compute="_compute_request_url",
        store=True,
        readonly=True,
    )
    max_retries = fields.Integer(
        string="Max Retries",
        required=True,
        default=DEFAULT_MAX_RETRIES,
        help="Maximum automatic retries after initial failure (0 disables retries).",
    )
    retry_delay_seconds = fields.Integer(
        string="Base Retry Delay (s)",
        required=True,
        default=DEFAULT_RETRY_DELAY_SECONDS,
        help="Initial backoff delay in seconds; doubles on each retry attempt.",
    )
    attempt_count = fields.Integer(string="Attempts", default=0, readonly=True)
    next_retry_at = fields.Datetime(string="Next Retry At", readonly=True)
    state = fields.Selection(
        selection=AsyncTaskState.selection(),
        string="Status",
        required=True,
        default=AsyncTaskState.DRAFT.value,
        readonly=True,
        index=True,
    )
    requested_by_id = fields.Many2one(
        comodel_name="res.users",
        string="Requested By",
        required=True,
        default=lambda self: self.env.user,
        readonly=True,
    )
    queued_at = fields.Datetime(string="Queued At", readonly=True)
    started_at = fields.Datetime(string="Started At", readonly=True)
    finished_at = fields.Datetime(string="Finished At", readonly=True)
    duration_seconds = fields.Float(string="Duration (s)", digits=(10, 2), readonly=True)
    http_status = fields.Integer(string="HTTP Status", readonly=True)
    response_preview = fields.Text(string="Response Preview", readonly=True)
    error_message = fields.Text(string="Error Message", readonly=True)
    attempt_log = fields.Text(string="Attempt History", readonly=True)

    @api.depends("target_type", "wait_seconds")
    def _compute_request_url(self) -> None:
        """Compute the preview endpoint URL or simulation description."""
        for task in self:
            seconds = max(task.wait_seconds or 0, 0)
            if task.target_type == AsyncTaskTarget.HTTPBIN_DELAY.value:
                task.request_url = HTTPBIN_DELAY_URL_TEMPLATE.format(seconds=seconds)
            elif task.target_type == AsyncTaskTarget.HTTPBIN_ERROR_503.value:
                task.request_url = HTTPBIN_STATUS_503_URL
            elif task.target_type == AsyncTaskTarget.FLAKY_RETRY_DEMO.value:
                task.request_url = (
                    f"{HTTPBIN_STATUS_503_URL} (attempts 1-{FLAKY_FAIL_ATTEMPTS}) -> "
                    f"{HTTPBIN_DELAY_URL_TEMPLATE.format(seconds=seconds)}"
                )
            else:
                task.request_url = f"local://sleep/{seconds}s"

    @api.constrains("target_type", "wait_seconds", "max_retries", "retry_delay_seconds")
    def _check_task_settings(self) -> None:
        """Validate wait_seconds and retry bounds against target-specific limits.

        httpbin.org caps `/delay/<n>` at 10 seconds, whereas local sleep supports longer tests.
        """
        httpbin_timed_targets = {
            AsyncTaskTarget.HTTPBIN_DELAY.value,
            AsyncTaskTarget.FLAKY_RETRY_DEMO.value,
        }
        for task in self:
            if task.wait_seconds < MIN_WAIT_SECONDS:
                raise ValidationError(
                    f"Wait seconds must be at least {MIN_WAIT_SECONDS}."
                )
            if (
                task.target_type in httpbin_timed_targets
                and task.wait_seconds > MAX_HTTPBIN_WAIT_SECONDS
            ):
                raise ValidationError(
                    f"httpbin.org caps /delay at {MAX_HTTPBIN_WAIT_SECONDS} seconds. "
                    "Switch Target to Local Simulated Wait for longer durations."
                )
            if (
                task.target_type == AsyncTaskTarget.LOCAL_SLEEP.value
                and task.wait_seconds > MAX_LOCAL_WAIT_SECONDS
            ):
                raise ValidationError(
                    f"Local simulated wait cannot exceed {MAX_LOCAL_WAIT_SECONDS} seconds."
                )
            if not 0 <= task.max_retries <= MAX_ALLOWED_RETRIES:
                raise ValidationError(
                    f"Max retries must be between 0 and {MAX_ALLOWED_RETRIES}."
                )
            if not MIN_RETRY_DELAY_SECONDS <= task.retry_delay_seconds <= MAX_RETRY_DELAY_SECONDS:
                raise ValidationError(
                    f"Base retry delay must be between {MIN_RETRY_DELAY_SECONDS} and "
                    f"{MAX_RETRY_DELAY_SECONDS} seconds."
                )

    def action_queue_background(self) -> dict:
        """Enqueue selected tasks from scratch for background execution and return immediately.

        Example:
            task.action_queue_background()
        """
        active_states = {AsyncTaskState.QUEUED.value, AsyncTaskState.RUNNING.value}
        if any(task.state in active_states for task in self):
            raise UserError("Selected task is already queued or running.")

        self.write(
            {
                "state": AsyncTaskState.QUEUED.value,
                "requested_by_id": self.env.user.id,
                "queued_at": fields.Datetime.now(),
                "started_at": False,
                "finished_at": False,
                "next_retry_at": False,
                "attempt_count": 0,
                "duration_seconds": 0.0,
                "http_status": 0,
                "response_preview": False,
                "error_message": False,
                "attempt_log": False,
            }
        )
        # _trigger() creates an ir.cron.trigger row and emits PostgreSQL NOTIFY post-commit,
        # waking the background cron worker almost immediately without blocking this HTTP request.
        self.env.ref(CRON_XML_ID)._trigger()
        return self._build_queued_notification(title="Queued in Background")

    def action_retry_now(self) -> dict:
        """Re-queue a waiting or failed task immediately while preserving attempt history."""
        eligible_states = {AsyncTaskState.RETRY_WAIT.value, AsyncTaskState.FAILED.value}
        if any(task.state not in eligible_states for task in self):
            raise UserError("Only failed or retry-waiting tasks can be retried.")

        self.write(
            {
                "state": AsyncTaskState.QUEUED.value,
                "requested_by_id": self.env.user.id,
                "queued_at": fields.Datetime.now(),
                "next_retry_at": False,
                "error_message": False,
            }
        )
        self.env.ref(CRON_XML_ID)._trigger()
        return self._build_queued_notification(title="Retry Queued Immediately")

    def _build_queued_notification(self, *, title: str) -> dict:
        """Build an immediate non-blocking toast action plus soft_reload."""
        count = len(self)
        message = (
            f"Task '{self.name}' queued. You will be notified of updates."
            if count == 1
            else f"{count} tasks queued. You will be notified as they run."
        )
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": title,
                "message": message,
                "type": "info",
                "sticky": False,
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }

    def action_quick_queue_httpbin(self) -> dict:
        """Create a default 5-second httpbin task and queue it immediately."""
        task = self.create(
            {
                "name": f"HTTPBin {DEFAULT_WAIT_SECONDS}s Delay",
                "target_type": AsyncTaskTarget.HTTPBIN_DELAY.value,
                "wait_seconds": DEFAULT_WAIT_SECONDS,
            }
        )
        return task.action_queue_background()

    def action_quick_queue_flaky_retry(self) -> dict:
        """Create a flaky task that fails twice with HTTP 503 then succeeds on attempt 3."""
        task = self.create(
            {
                "name": "Flaky API (Retries -> Success)",
                "target_type": AsyncTaskTarget.FLAKY_RETRY_DEMO.value,
                "wait_seconds": FLAKY_SUCCESS_WAIT_SECONDS,
                "max_retries": DEFAULT_MAX_RETRIES,
                "retry_delay_seconds": DEFAULT_RETRY_DELAY_SECONDS,
            }
        )
        return task.action_queue_background()

    def action_quick_queue_failing_503(self) -> dict:
        """Create a failing HTTP 503 task that exhausts retries and ends in Failed."""
        task = self.create(
            {
                "name": "Failing HTTP 503 (Exhausts Retries)",
                "target_type": AsyncTaskTarget.HTTPBIN_ERROR_503.value,
                "wait_seconds": FLAKY_SUCCESS_WAIT_SECONDS,
                "max_retries": DEFAULT_MAX_RETRIES,
                "retry_delay_seconds": DEFAULT_RETRY_DELAY_SECONDS,
            }
        )
        return task.action_queue_background()

    def action_run_blocking_now(self) -> dict:
        """Run a single task synchronously in the HTTP worker for side-by-side comparison.

        Intended strictly for demonstrating why blocking long API calls freezes the UI.
        """
        self.ensure_one()
        if self.state in {AsyncTaskState.QUEUED.value, AsyncTaskState.RUNNING.value}:
            raise UserError("Task is already queued or running.")

        self.write(
            {
                "requested_by_id": self.env.user.id,
                "state": AsyncTaskState.RUNNING.value,
                "queued_at": False,
                "started_at": fields.Datetime.now(),
                "finished_at": False,
                "next_retry_at": False,
                "attempt_count": 0,
                "duration_seconds": 0.0,
                "http_status": 0,
                "response_preview": False,
                "error_message": False,
                "attempt_log": False,
            }
        )
        self._execute_single_task(allow_retry=False)
        is_done = self.state == AsyncTaskState.DONE.value
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": "Blocking Call Finished" if is_done else "Blocking Call Failed",
                "message": (
                    f"Completed synchronously in {self.duration_seconds:.2f}s (the UI waited)."
                    if is_done
                    else f"Failed after {self.duration_seconds:.2f}s: {self.error_message}"
                ),
                "type": "success" if is_done else "danger",
                "sticky": False,
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }

    def action_reset_to_draft(self) -> None:
        """Reset completed, waiting, or failed tasks back to draft so they can be re-run."""
        if any(
            task.state in {AsyncTaskState.QUEUED.value, AsyncTaskState.RUNNING.value}
            for task in self
        ):
            raise UserError("Cannot reset a task while it is queued or running.")
        self.write(
            {
                "state": AsyncTaskState.DRAFT.value,
                "next_retry_at": False,
            }
        )

    def action_refresh_tasks(self) -> dict:
        """Reload the current view so latest background task statuses appear."""
        return {"type": "ir.actions.client", "tag": "soft_reload"}

    @api.model
    def _ready_tasks_domain(self, now) -> list:
        """Return the domain selecting newly queued tasks plus due retry-waiting tasks."""
        return [
            "|",
            ("state", "=", AsyncTaskState.QUEUED.value),
            "&",
            ("state", "=", AsyncTaskState.RETRY_WAIT.value),
            "|",
            ("next_retry_at", "=", False),
            ("next_retry_at", "<=", now),
        ]

    @api.model
    def _cron_process_queued_tasks(self, batch_size: int = DEFAULT_BATCH_SIZE) -> int:
        """Execute ready queued/retry-waiting tasks in FIFO order and notify requesters.

        Args:
            batch_size: Maximum number of ready tasks to claim in one cron batch.

        Returns:
            Number of task attempts executed during this run.
        """
        now = fields.Datetime.now()
        ready_domain = self._ready_tasks_domain(now)
        tasks = self.search(ready_domain, order="queued_at asc, id asc", limit=batch_size)
        if not tasks:
            return 0

        total_ready = self.search_count(ready_domain)
        self._commit_worker_progress(done=0, remaining=total_ready)

        processed = 0
        claimable_states = {AsyncTaskState.QUEUED.value, AsyncTaskState.RETRY_WAIT.value}
        for task in tasks:
            if task.state not in claimable_states:
                continue

            task.write(
                {
                    "state": AsyncTaskState.RUNNING.value,
                    "started_at": fields.Datetime.now(),
                    "next_retry_at": False,
                }
            )
            # Commit "running" state before blocking on external I/O so the UI reflects live work.
            self._commit_worker_progress(
                done=processed,
                remaining=max(total_ready - processed, 0),
            )

            task._execute_single_task(allow_retry=True)
            task._notify_requester()
            processed += 1

            self._commit_worker_progress(
                done=processed,
                remaining=max(total_ready - processed, 0),
            )

        if self.search_count(self._ready_tasks_domain(fields.Datetime.now())) > 0:
            self.env.ref(CRON_XML_ID)._trigger()
        return processed

    @api.model
    def _commit_worker_progress(
        self,
        *,
        done: int = 0,
        remaining: int = 0,
    ) -> None:
        """Report cron progress and commit when running inside an ir.cron context.

        Skips raw cr.commit() outside an ir.cron progress context so TransactionCase tests
        and manual calls stay transaction-safe.
        """
        if not self.env.context.get("ir_cron_progress_id"):
            return
        self.env["ir.cron"]._notify_progress(done=done, remaining=remaining)
        self.env.cr.commit()

    def _execute_single_task(self, *, allow_retry: bool = True) -> None:
        """Execute one attempt of the task and transition to done, retry_wait, or failed."""
        self.ensure_one()
        attempt = self.attempt_count + 1
        total_allowed = 1 + max(self.max_retries, 0)
        started_mono = time.monotonic()
        now = fields.Datetime.now()

        try:
            status_code, preview = self._dispatch_target_call(attempt=attempt)
            elapsed = round(time.monotonic() - started_mono, 2)
            log_line = (
                f"[Attempt {attempt}/{total_allowed}] {fields.Datetime.to_string(now)} "
                f"DONE ({elapsed:.2f}s, status {status_code})"
            )
            self.write(
                {
                    "state": AsyncTaskState.DONE.value,
                    "attempt_count": attempt,
                    "finished_at": now,
                    "next_retry_at": False,
                    "duration_seconds": elapsed,
                    "http_status": status_code,
                    "response_preview": preview,
                    "error_message": False,
                    "attempt_log": self._append_attempt_log(log_line),
                }
            )
        except Exception as exc:
            elapsed = round(time.monotonic() - started_mono, 2)
            self._handle_attempt_failure(
                exc=exc,
                attempt=attempt,
                total_allowed=total_allowed,
                elapsed=elapsed,
                failed_at=now,
                allow_retry=allow_retry,
            )

    def _handle_attempt_failure(
        self,
        *,
        exc: Exception,
        attempt: int,
        total_allowed: int,
        elapsed: float,
        failed_at,
        allow_retry: bool,
    ) -> None:
        """Record an attempt error and either schedule an exponential retry or mark failed."""
        http_status = getattr(getattr(exc, "response", None), "status_code", 0) or 0
        if allow_retry and attempt < total_allowed:
            delay_seconds = self.retry_delay_seconds * (2 ** (attempt - 1))
            next_retry = failed_at + timedelta(seconds=delay_seconds)
            log_line = (
                f"[Attempt {attempt}/{total_allowed}] {fields.Datetime.to_string(failed_at)} "
                f"FAILED ({elapsed:.2f}s): {exc} -> retry #{attempt} in {delay_seconds}s"
            )
            self.write(
                {
                    "state": AsyncTaskState.RETRY_WAIT.value,
                    "attempt_count": attempt,
                    "finished_at": failed_at,
                    "next_retry_at": next_retry,
                    "duration_seconds": elapsed,
                    "http_status": http_status,
                    "error_message": str(exc),
                    "attempt_log": self._append_attempt_log(log_line),
                }
            )
            # Schedule future cron wake-up; Odoo executes deferred triggers with ~1m granularity.
            self.env.ref(CRON_XML_ID)._trigger(at=next_retry)
            return

        log_line = (
            f"[Attempt {attempt}/{total_allowed}] {fields.Datetime.to_string(failed_at)} "
            f"FAILED PERMANENTLY ({elapsed:.2f}s): {exc}"
        )
        self.write(
            {
                "state": AsyncTaskState.FAILED.value,
                "attempt_count": attempt,
                "finished_at": failed_at,
                "next_retry_at": False,
                "duration_seconds": elapsed,
                "http_status": http_status,
                "error_message": str(exc),
                "attempt_log": self._append_attempt_log(log_line),
            }
        )

    def _append_attempt_log(self, line: str) -> str:
        """Append one attempt summary line onto attempt_log."""
        return f"{self.attempt_log}\n{line}" if self.attempt_log else line

    def _dispatch_target_call(self, *, attempt: int) -> tuple[int, str]:
        """Run the configured target backend for the current attempt number."""
        self.ensure_one()
        if self.target_type == AsyncTaskTarget.HTTPBIN_DELAY.value:
            return self._call_httpbin(HTTPBIN_DELAY_URL_TEMPLATE.format(seconds=self.wait_seconds))
        if self.target_type == AsyncTaskTarget.HTTPBIN_ERROR_503.value:
            return self._call_httpbin(HTTPBIN_STATUS_503_URL)
        if self.target_type == AsyncTaskTarget.FLAKY_RETRY_DEMO.value:
            url = (
                HTTPBIN_STATUS_503_URL
                if attempt <= FLAKY_FAIL_ATTEMPTS
                else HTTPBIN_DELAY_URL_TEMPLATE.format(seconds=self.wait_seconds)
            )
            return self._call_httpbin(url)
        if self.target_type == AsyncTaskTarget.LOCAL_SLEEP.value:
            return self._run_local_sleep()
        raise ValidationError(f"Unsupported task target: {self.target_type}")

    def _call_httpbin(self, url: str) -> tuple[int, str]:
        """Call an httpbin endpoint and return HTTP status + body preview, raising on HTTP errors."""
        self.ensure_one()
        timeout = self.wait_seconds + HTTP_EXTRA_TIMEOUT_SECONDS
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
        return response.status_code, response.text[:RESPONSE_PREVIEW_LIMIT]

    def _run_local_sleep(self) -> tuple[int, str]:
        """Sleep for wait_seconds to simulate deterministic offline background work."""
        self.ensure_one()
        time.sleep(self.wait_seconds)
        return 0, f"Simulated {self.wait_seconds}s background task completed offline."

    def _notify_requester(self) -> None:
        """Push a real-time toast to the user who queued the task over Odoo bus.bus.

        Notice we target ``self.requested_by_id`` rather than ``self.env.user``, because
        cron workers run as OdooBot and would otherwise drop notifications meant for the user.
        """
        self.ensure_one()
        if not self.requested_by_id:
            return

        total_allowed = 1 + max(self.max_retries, 0)
        if self.state == AsyncTaskState.DONE.value:
            payload = {
                "title": f"Task Finished: {self.name}",
                "message": (
                    f"Completed on attempt {self.attempt_count}/{total_allowed} "
                    f"in {self.duration_seconds:.2f}s"
                    + (f" (HTTP {self.http_status})." if self.http_status else ".")
                ),
                "type": "success",
                "sticky": True,
            }
        elif self.state == AsyncTaskState.RETRY_WAIT.value:
            retry_time = fields.Datetime.to_string(self.next_retry_at)
            payload = {
                "title": f"Task Retry Scheduled: {self.name}",
                "message": (
                    f"Attempt {self.attempt_count}/{total_allowed} failed "
                    f"({self.error_message}). Next retry after {retry_time} UTC."
                ),
                "type": "warning",
                "sticky": False,
            }
        else:
            payload = {
                "title": f"Task Failed: {self.name}",
                "message": (
                    f"Failed permanently after {self.attempt_count}/{total_allowed} "
                    f"attempts: {self.error_message}"
                ),
                "type": "danger",
                "sticky": True,
            }

        self.requested_by_id._bus_send("simple_notification", payload)
