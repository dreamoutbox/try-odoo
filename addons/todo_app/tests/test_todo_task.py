from odoo.tests import TransactionCase, tagged

from ..models.todo_priority import TodoPriority
from ..models.todo_state import TodoState


@tagged("post_install", "-at_install")
class TestTodoTask(TransactionCase):
    """Unit tests for the todo.task model workflow and defaults."""

    def test_defaults_on_create(self) -> None:
        """Verify new tasks start in the todo state with normal priority.

        Parameters:
            self (TestTodoTask): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /todo_app --stop-after-init
        """
        task = self.env["todo.task"].create({"name": "Write documentation"})

        self.assertEqual(task.state, TodoState.TODO.value)
        self.assertEqual(task.priority, TodoPriority.NORMAL.value)
        self.assertEqual(task.user_id, self.env.user)
        self.assertFalse(task.is_done)

    def test_workflow_transitions(self) -> None:
        """Verify state transitions and is_done computation across actions.

        Parameters:
            self (TestTodoTask): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /todo_app --stop-after-init
        """
        task = self.env["todo.task"].create({"name": "Ship Odoo 20 module"})

        task.action_start()
        self.assertEqual(task.state, TodoState.IN_PROGRESS.value)
        self.assertFalse(task.is_done)

        task.action_mark_done()
        self.assertEqual(task.state, TodoState.DONE.value)
        self.assertTrue(task.is_done)

        task.action_reset()
        self.assertEqual(task.state, TodoState.TODO.value)
        self.assertFalse(task.is_done)
