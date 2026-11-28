from odoo.tests import TransactionCase, tagged

from odoo.addons.todo_app.models.todo_state import TodoState


@tagged("post_install", "-at_install")
class TestTodoTaskExt(TransactionCase):
    """Unit tests verifying todo_app_ext extends todo_app model and data."""

    def test_completion_timestamp_lifecycle(self) -> None:
        """Verify action_mark_done stamps completed_at and action_reset clears it.

        Parameters:
            self (TestTodoTaskExt): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /todo_app_ext --http-port=8070 --stop-after-init
        """
        task = self.env["todo.task"].create({
            "name": "Track completion time",
            "estimated_hours": 2.0,
        })

        self.assertEqual(task.estimated_hours, 2.0)
        self.assertFalse(task.completed_at)

        task.action_mark_done()
        self.assertEqual(task.state, TodoState.DONE.value)
        self.assertTrue(task.completed_at)

        task.action_reset()
        self.assertEqual(task.state, TodoState.TODO.value)
        self.assertFalse(task.completed_at)

    def test_cross_addon_data_modification(self) -> None:
        """Verify todo_app_ext modified todo_app's action and seeded a sample task.

        Parameters:
            self (TestTodoTaskExt): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /todo_app_ext --http-port=8070 --stop-after-init
        """
        action = self.env.ref("todo_app.action_todo_task")
        self.assertEqual(action.name, "Tracked Tasks")

        sample_task = self.env.ref("todo_app_ext.todo_task_sample_ext")
        self.assertEqual(sample_task.estimated_hours, 1.5)
