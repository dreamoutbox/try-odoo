from odoo.tests import TransactionCase, tagged

from odoo.addons.todo_app.models.todo_priority import TodoPriority
from odoo.addons.todo_app.models.todo_state import TodoState


@tagged("post_install", "-at_install")
class TestTodoDashboardService(TransactionCase):
    """Unit tests verifying todo.dashboard.service loads live data from todo_app."""

    def setUp(self) -> None:
        super().setUp()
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

    def test_get_tasks_and_counts(self) -> None:
        """Verify get_tasks and get_task_counts read live todo.task records accurately.

        Parameters:
            self (TestTodoDashboardService): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /todo_dashboard --http-port=8070 --stop-after-init
        """
        service = self.env["todo.dashboard.service"]

        self.assertEqual(len(service.get_tasks()), 3)
        self.assertEqual(service.get_tasks(priority=TodoPriority.HIGH), self.task_high)
        self.assertEqual(service.get_tasks(state=TodoState.DONE), self.task_done)

        counts = service.get_task_counts()
        self.assertEqual(counts, {"total": 3, "todo": 1, "in_progress": 1, "done": 1})

    def test_action_open_tasks_returns_live_window_action(self) -> None:
        """Verify action_open_tasks returns a window action pointing at todo.task.

        Parameters:
            self (TestTodoDashboardService): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /todo_dashboard --http-port=8070 --stop-after-init
        """
        service = self.env["todo.dashboard.service"]
        action = service.action_open_tasks(
            title="Open Todo Tasks",
            domain=[("state", "!=", TodoState.DONE.value)],
        )

        self.assertEqual(action["res_model"], "todo.task")
        self.assertEqual(action["name"], "Open Todo Tasks")
        self.assertEqual(action["domain"], [("state", "!=", TodoState.DONE.value)])

    def test_dashboard_menu_visible_to_internal_user(self) -> None:
        """Verify Todo Dashboard root menu is visible in the app switcher.

        Parameters:
            self (TestTodoDashboardService): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /todo_dashboard --http-port=8070 --stop-after-init
        """
        admin_user = self.env.ref("base.user_admin")
        root_menu = self.env.ref("todo_dashboard.menu_todo_dashboard_root")
        visible_menus = self.env["ir.ui.menu"].with_user(admin_user)._visible_menu_ids()
        self.assertIn(root_menu.id, visible_menus)

    def test_default_todo_task_views_remain_editable(self) -> None:
        """Verify todo_dashboard views do not override todo_app's default list/search views.

        Parameters:
            self (TestTodoDashboardService): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /todo_dashboard --http-port=8070 --stop-after-init
        """
        task_model = self.env["todo.task"]
        self.assertEqual(
            task_model.get_view(view_type="list")["id"],
            self.env.ref("todo_app.view_todo_task_list").id,
        )
        self.assertEqual(
            task_model.get_view(view_type="search")["id"],
            self.env.ref("todo_app.view_todo_task_search").id,
        )
