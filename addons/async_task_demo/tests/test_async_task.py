from datetime import timedelta
from unittest.mock import MagicMock, patch

import requests

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.service.model import call_kw
from odoo.tests.common import TransactionCase, new_test_user

from ..models.async_task_state import AsyncTaskState
from ..models.async_task_target import AsyncTaskTarget


def _mock_response(status_code: int, text: str) -> MagicMock:
    """Create a mock requests.Response object that raises HTTPError on >=400 statuses."""
    response = MagicMock()
    response.status_code = status_code
    response.text = text
    if status_code >= 400:
        err = requests.HTTPError(f"{status_code} Server Error")
        err.response = response
        response.raise_for_status.side_effect = err
    else:
        response.raise_for_status.return_value = None
    return response


class TestAsyncTask(TransactionCase):
    """Tests for non-blocking queuing, worker execution, retries, and bus notifications."""

    def test_queue_background_marks_queued_and_creates_cron_trigger(self) -> None:
        """Verify action_queue_background queues the task, triggers ir.cron, and returns toast."""
        task = self.env["async.task"].create(
            {
                "name": "Test Queued Task",
                "target_type": AsyncTaskTarget.HTTPBIN_DELAY.value,
                "wait_seconds": 3,
            }
        )
        cron = self.env.ref("async_task_demo.ir_cron_process_async_tasks")
        before_triggers = self.env["ir.cron.trigger"].search_count(
            [("cron_id", "=", cron.id)]
        )

        action = task.action_queue_background()

        after_triggers = self.env["ir.cron.trigger"].search_count(
            [("cron_id", "=", cron.id)]
        )
        self.assertEqual(task.state, AsyncTaskState.QUEUED.value)
        self.assertTrue(task.queued_at)
        self.assertEqual(after_triggers, before_triggers + 1)
        self.assertEqual(action["type"], "ir.actions.client")
        self.assertEqual(action["tag"], "display_notification")

    def test_cron_worker_executes_httpbin_and_notifies_requester(self) -> None:
        """Verify worker runs queued HTTPBin task as superuser and notifies requested_by_id."""
        requester = new_test_user(
            self.env,
            login="async_demo_requester",
            groups="base.group_user",
        )
        task = self.env["async.task"].with_user(requester).create(
            {
                "name": "Mocked HTTPBin",
                "target_type": AsyncTaskTarget.HTTPBIN_DELAY.value,
                "wait_seconds": 2,
            }
        )
        task.with_user(requester).action_queue_background()

        fake_response = _mock_response(200, '{"args": {}, "url": "https://httpbin.org/delay/2"}')
        bus_calls = []

        def _capture_bus_send(user_record, notification_type, message, /, *, subchannel=None):
            bus_calls.append((user_record.id, notification_type, message))

        with (
            patch(
                "odoo.addons.async_task_demo.models.async_task.requests.get",
                return_value=fake_response,
            ) as mock_get,
            patch(
                "odoo.addons.bus.models.bus_listener_mixin.BusListenerMixin._bus_send",
                autospec=True,
                side_effect=_capture_bus_send,
            ),
        ):
            processed = self.env["async.task"].sudo()._cron_process_queued_tasks()

        mock_get.assert_called_once_with("https://httpbin.org/delay/2", timeout=12)
        self.assertEqual(processed, 1)
        self.assertEqual(task.state, AsyncTaskState.DONE.value)
        self.assertEqual(task.attempt_count, 1)
        self.assertEqual(task.http_status, 200)
        self.assertIn("httpbin.org/delay/2", task.response_preview)
        self.assertEqual(len(bus_calls), 1)
        self.assertEqual(bus_calls[0][0], requester.id)
        self.assertEqual(bus_calls[0][1], "simple_notification")
        self.assertEqual(bus_calls[0][2]["type"], "success")
        self.assertTrue(bus_calls[0][2]["sticky"])

    def test_cron_worker_fails_immediately_when_retries_zero(self) -> None:
        """Verify max_retries=0 marks a failing task permanently failed on attempt 1."""
        requester = new_test_user(
            self.env,
            login="async_demo_no_retry_user",
            groups="base.group_user",
        )
        task = self.env["async.task"].with_user(requester).create(
            {
                "name": "No-Retry Timeout",
                "target_type": AsyncTaskTarget.HTTPBIN_DELAY.value,
                "wait_seconds": 4,
                "max_retries": 0,
            }
        )
        task.with_user(requester).action_queue_background()

        bus_calls = []

        def _capture_bus_send(user_record, notification_type, message, /, *, subchannel=None):
            bus_calls.append((user_record.id, notification_type, message))

        with (
            patch(
                "odoo.addons.async_task_demo.models.async_task.requests.get",
                side_effect=requests.Timeout("read timed out"),
            ),
            patch(
                "odoo.addons.bus.models.bus_listener_mixin.BusListenerMixin._bus_send",
                autospec=True,
                side_effect=_capture_bus_send,
            ),
        ):
            processed = self.env["async.task"].sudo()._cron_process_queued_tasks()

        self.assertEqual(processed, 1)
        self.assertEqual(task.state, AsyncTaskState.FAILED.value)
        self.assertEqual(task.attempt_count, 1)
        self.assertIn("read timed out", task.error_message)
        self.assertIn("FAILED PERMANENTLY", task.attempt_log)
        self.assertEqual(bus_calls[0][0], requester.id)
        self.assertEqual(bus_calls[0][2]["type"], "danger")

    def test_flaky_task_schedules_backoff_retries_and_succeeds_on_third_attempt(self) -> None:
        """Verify flaky target fails attempts 1-2 with exponential backoff, then succeeds on 3."""
        requester = new_test_user(
            self.env,
            login="async_demo_flaky_user",
            groups="base.group_user",
        )
        task = self.env["async.task"].with_user(requester).create(
            {
                "name": "Flaky Retry Demo",
                "target_type": AsyncTaskTarget.FLAKY_RETRY_DEMO.value,
                "wait_seconds": 2,
                "max_retries": 2,
                "retry_delay_seconds": 15,
            }
        )
        task.with_user(requester).action_queue_background()

        bus_calls = []

        def _capture_bus_send(user_record, notification_type, message, /, *, subchannel=None):
            bus_calls.append((user_record.id, notification_type, message))

        responses = [
            _mock_response(503, "Service Unavailable"),
            _mock_response(503, "Service Unavailable"),
            _mock_response(200, '{"ok": true}'),
        ]

        with (
            patch(
                "odoo.addons.async_task_demo.models.async_task.requests.get",
                side_effect=responses,
            ) as mock_get,
            patch(
                "odoo.addons.bus.models.bus_listener_mixin.BusListenerMixin._bus_send",
                autospec=True,
                side_effect=_capture_bus_send,
            ),
        ):
            worker = self.env["async.task"].sudo()

            # Attempt 1 fails -> retry_wait (+15s backoff), warning notification.
            self.assertEqual(worker._cron_process_queued_tasks(), 1)
            self.assertEqual(task.state, AsyncTaskState.RETRY_WAIT.value)
            self.assertEqual(task.attempt_count, 1)
            self.assertEqual(task.http_status, 503)
            self.assertTrue(task.next_retry_at > fields.Datetime.now())
            self.assertEqual(bus_calls[-1][2]["type"], "warning")

            # Early cron tick before next_retry_at must NOT run attempt 2 prematurely.
            self.assertEqual(worker._cron_process_queued_tasks(), 0)
            self.assertEqual(task.attempt_count, 1)

            # Simulate time reaching next_retry_at -> attempt 2 fails (+30s doubled backoff).
            task.write({"next_retry_at": fields.Datetime.now() - timedelta(seconds=1)})
            self.assertEqual(worker._cron_process_queued_tasks(), 1)
            self.assertEqual(task.state, AsyncTaskState.RETRY_WAIT.value)
            self.assertEqual(task.attempt_count, 2)
            self.assertIn("retry #2 in 30s", task.attempt_log)
            self.assertEqual(bus_calls[-1][2]["type"], "warning")

            # Simulate time reaching attempt 3 -> succeeds with /delay/2.
            task.write({"next_retry_at": fields.Datetime.now() - timedelta(seconds=1)})
            self.assertEqual(worker._cron_process_queued_tasks(), 1)
            self.assertEqual(task.state, AsyncTaskState.DONE.value)
            self.assertEqual(task.attempt_count, 3)
            self.assertEqual(task.http_status, 200)
            self.assertFalse(task.next_retry_at)
            self.assertEqual(bus_calls[-1][2]["type"], "success")

        called_urls = [call.args[0] for call in mock_get.call_args_list]
        self.assertEqual(
            called_urls,
            [
                "https://httpbin.org/status/503",
                "https://httpbin.org/status/503",
                "https://httpbin.org/delay/2",
            ],
        )

    def test_persistent_503_exhausts_retries_and_manual_retry_preserves_history(self) -> None:
        """Verify 503 failure exhausts max_retries -> FAILED, and Retry Now preserves log."""
        task = self.env["async.task"].create(
            {
                "name": "Persistent 503",
                "target_type": AsyncTaskTarget.HTTPBIN_ERROR_503.value,
                "max_retries": 1,
                "retry_delay_seconds": 10,
            }
        )
        task.action_queue_background()

        with (
            patch(
                "odoo.addons.async_task_demo.models.async_task.requests.get",
                side_effect=[
                    _mock_response(503, "Bad Gateway"),
                    _mock_response(503, "Still Down"),
                ],
            ),
            patch(
                "odoo.addons.bus.models.bus_listener_mixin.BusListenerMixin._bus_send",
                autospec=True,
            ),
        ):
            worker = self.env["async.task"].sudo()
            worker._cron_process_queued_tasks()
            self.assertEqual(task.state, AsyncTaskState.RETRY_WAIT.value)
            task.write({"next_retry_at": fields.Datetime.now() - timedelta(seconds=1)})
            worker._cron_process_queued_tasks()

        self.assertEqual(task.state, AsyncTaskState.FAILED.value)
        self.assertEqual(task.attempt_count, 2)
        self.assertIn("FAILED PERMANENTLY", task.attempt_log)

        action = task.action_retry_now()
        self.assertEqual(action["params"]["title"], "Retry Queued Immediately")
        self.assertEqual(task.state, AsyncTaskState.QUEUED.value)
        self.assertEqual(task.attempt_count, 2)
        self.assertIn("[Attempt 1/2]", task.attempt_log)

    def test_constraints_and_quick_queue_actions(self) -> None:
        """Verify wait/retry validation bounds and list-header quick queue buttons."""
        with self.assertRaises(ValidationError):
            self.env["async.task"].create(
                {
                    "name": "Too Long HTTPBin",
                    "target_type": AsyncTaskTarget.HTTPBIN_DELAY.value,
                    "wait_seconds": 11,
                }
            )
        with self.assertRaises(ValidationError):
            self.env["async.task"].create(
                {
                    "name": "Invalid Retry Delay",
                    "retry_delay_seconds": 1,
                }
            )

        before = self.env["async.task"].search_count([])
        self.env["async.task"].action_quick_queue_httpbin()
        self.env["async.task"].action_quick_queue_flaky_retry()
        self.env["async.task"].action_quick_queue_failing_503()
        after = self.env["async.task"].search_count([])
        self.assertEqual(after, before + 3)

        queued_task = self.env["async.task"].search([], order="id desc", limit=1)
        with self.assertRaises(UserError):
            queued_task.action_queue_background()

    def test_call_kw_button_actions_accept_empty_and_record_ids(self) -> None:
        """Verify UI object buttons work through call_kw (list empty ids and form ids)."""
        model = self.env["async.task"]
        for method_name in (
            "action_quick_queue_httpbin",
            "action_quick_queue_flaky_retry",
            "action_quick_queue_failing_503",
        ):
            action = call_kw(model, method_name, [[]], {})
            self.assertEqual(action["tag"], "display_notification")

        sample = model.create({"name": "Form Refresh Target"})
        self.assertEqual(
            call_kw(model, "action_refresh_tasks", [[]], {}),
            {"type": "ir.actions.client", "tag": "soft_reload"},
        )
        self.assertEqual(
            call_kw(model, "action_refresh_tasks", [[sample.id]], {}),
            {"type": "ir.actions.client", "tag": "soft_reload"},
        )

    def test_menu_visible_to_internal_user(self) -> None:
        """Verify standalone Background Tasks menus are visible to normal internal users."""
        user = new_test_user(
            self.env,
            login="async_demo_menu_user",
            groups="base.group_user",
        )
        root_menu = self.env.ref("async_task_demo.menu_async_task_demo_root")
        tasks_menu = self.env.ref("async_task_demo.menu_async_tasks")

        visible_ids = self.env["ir.ui.menu"].with_user(user)._visible_menu_ids()
        self.assertIn(root_menu.id, visible_ids)
        self.assertIn(tasks_menu.id, visible_ids)
