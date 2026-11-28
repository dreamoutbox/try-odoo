from odoo.tests import TransactionCase, tagged

from odoo.addons.todo_app.models.todo_priority import TodoPriority
from odoo.addons.todo_app.models.todo_state import TodoState

from ..models.summary_scope import SummaryScope


@tagged("post_install", "-at_install")
class TestTodoSummary(TransactionCase):
    """Unit tests verifying todo.summary queries and summarizes todo.task records."""

    def setUp(self) -> None:
        super().setUp()
        # Clear pre-existing tasks inside this test transaction for deterministic counts.
        self.env["todo.task"].search([]).unlink()
        self.task_open = self.env["todo.task"].create({
            "name": "Open Normal Task",
            "priority": TodoPriority.NORMAL.value,
            "state": TodoState.TODO.value,
        })
        self.task_high = self.env["todo.task"].create({
            "name": "Urgent In-Progress Task",
            "priority": TodoPriority.HIGH.value,
            "state": TodoState.IN_PROGRESS.value,
        })
        self.task_done = self.env["todo.task"].create({
            "name": "Finished Task",
            "priority": TodoPriority.LOW.value,
            "state": TodoState.DONE.value,
        })

    def test_load_all_tasks(self) -> None:
        """Verify ALL scope fetches every todo.task and computes per-state counts.

        Parameters:
            self (TestTodoSummary): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /todo_dashboard --http-port=8070 --stop-after-init
        """
        summary = self.env["todo.summary"].create({
            "name": "All Tasks Snapshot",
            "scope": SummaryScope.ALL.value,
        })
        summary.action_load_tasks()

        self.assertEqual(summary.total_count, 3)
        self.assertEqual(summary.todo_count, 1)
        self.assertEqual(summary.in_progress_count, 1)
        self.assertEqual(summary.done_count, 1)
        self.assertTrue(summary.last_synced_at)
        self.assertIn("Urgent In-Progress Task", summary.summary_text)

    def test_load_filtered_scopes_and_open_action(self) -> None:
        """Verify OPEN_ONLY and HIGH_PRIORITY scopes filter todo.task records accurately.

        Parameters:
            self (TestTodoSummary): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /todo_dashboard --http-port=8070 --stop-after-init
        """
        open_summary = self.env["todo.summary"].create({
            "name": "Open Snapshot",
            "scope": SummaryScope.OPEN_ONLY.value,
        })
        open_summary.action_load_tasks()
        self.assertEqual(open_summary.total_count, 2)
        self.assertEqual(open_summary.done_count, 0)

        high_summary = self.env["todo.summary"].create({
            "name": "High Priority Snapshot",
            "scope": SummaryScope.HIGH_PRIORITY.value,
        })
        high_summary.action_load_tasks()
        self.assertEqual(high_summary.task_ids, self.task_high)

        action = high_summary.action_open_source_tasks()
        self.assertEqual(action["res_model"], "todo.task")
        self.assertEqual(action["domain"], [("id", "in", [self.task_high.id])])
