from odoo import api, models

from odoo.addons.todo_app.models.todo_priority import TodoPriority
from odoo.addons.todo_app.models.todo_state import TodoState


class TodoDashboardService(models.AbstractModel):
    """Stateless service that queries live todo.task records for Todo Dashboard."""

    _name = "todo.dashboard.service"
    _description = "Todo Dashboard Data Loader"

    @api.model
    def get_tasks(
        self,
        state: TodoState | None = None,
        priority: TodoPriority | None = None,
    ):
        """Query live todo.task records from todo_app with optional filters.

        Parameters:
            state (TodoState | None): Optional workflow state filter.
            priority (TodoPriority | None): Optional priority level filter.

        Returns:
            recordset: Matching todo.task records.

        Example:
            open_high = env["todo.dashboard.service"].get_tasks(
                state=TodoState.TODO,
                priority=TodoPriority.HIGH,
            )
        """
        domain = []
        if state is not None:
            domain.append(("state", "=", state.value))
        if priority is not None:
            domain.append(("priority", "=", priority.value))
        return self.env["todo.task"].search(domain)

    @api.model
    def get_task_counts(self) -> dict[str, int]:
        """Return live task counts grouped by workflow state from todo_app.

        Returns:
            dict[str, int]: Counts for total, todo, in_progress, and done tasks.

        Example:
            counts = env["todo.dashboard.service"].get_task_counts()
        """
        task_model = self.env["todo.task"]
        return {
            "total": task_model.search_count([]),
            "todo": task_model.search_count([("state", "=", TodoState.TODO.value)]),
            "in_progress": task_model.search_count(
                [("state", "=", TodoState.IN_PROGRESS.value)]
            ),
            "done": task_model.search_count([("state", "=", TodoState.DONE.value)]),
        }

    @api.model
    def action_open_tasks(
        self,
        title: str = "All Todo Tasks",
        domain: list | None = None,
    ) -> dict:
        """Load live todo.task records and return a window action using dashboard views.

        Parameters:
            title (str): Display title for the opened view.
            domain (list | None): Optional Odoo search domain for todo.task.

        Returns:
            dict: ir.actions.act_window dictionary targeting todo.task.

        Example:
            action = env["todo.dashboard.service"].action_open_tasks()
        """
        list_view = self.env.ref("todo_dashboard.view_todo_dashboard_task_list")
        search_view = self.env.ref("todo_dashboard.view_todo_dashboard_task_search")
        return {
            "type": "ir.actions.act_window",
            "name": title,
            "res_model": "todo.task",
            "view_mode": "list,form",
            "views": [(list_view.id, "list"), (False, "form")],
            "search_view_id": [search_view.id, "search"],
            "domain": domain or [],
        }
