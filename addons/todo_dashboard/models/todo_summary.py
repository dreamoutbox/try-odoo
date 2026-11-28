from odoo import fields, models

from odoo.addons.todo_app.models.todo_priority import TodoPriority
from odoo.addons.todo_app.models.todo_state import TodoState

from .summary_scope import SummaryScope


class TodoSummary(models.Model):
    """Standalone snapshot model that reads and summarizes todo.task records."""

    _name = "todo.summary"
    _description = "Todo Summary Snapshot"
    _order = "create_date desc, id desc"

    name = fields.Char(string="Snapshot Name", required=True, default="Todo Snapshot")
    scope = fields.Selection(
        selection=SummaryScope.selection(),
        string="Filter Scope",
        default=SummaryScope.ALL.value,
        required=True,
    )
    last_synced_at = fields.Datetime(string="Last Synced", readonly=True)
    total_count = fields.Integer(string="Total Tasks", readonly=True)
    todo_count = fields.Integer(string="To Do", readonly=True)
    in_progress_count = fields.Integer(string="In Progress", readonly=True)
    done_count = fields.Integer(string="Done", readonly=True)
    summary_text = fields.Text(string="Breakdown", readonly=True)
    task_ids = fields.Many2many(
        comodel_name="todo.task",
        relation="todo_summary_task_rel",
        column1="summary_id",
        column2="task_id",
        string="Fetched Tasks",
        readonly=True,
    )

    def _build_task_domain(self) -> list:
        """Build an Odoo search domain for todo.task based on the selected scope.

        Parameters:
            self (TodoSummary): Single summary record.

        Returns:
            list: Odoo domain list passed to env['todo.task'].search().

        Example:
            domain = summary._build_task_domain()
        """
        self.ensure_one()
        if self.scope == SummaryScope.OPEN_ONLY.value:
            return [("state", "!=", TodoState.DONE.value)]
        if self.scope == SummaryScope.HIGH_PRIORITY.value:
            return [("priority", "=", TodoPriority.HIGH.value)]
        return []

    def action_load_tasks(self) -> None:
        """Query todo.task records from todo_app and refresh snapshot metrics.

        Parameters:
            self (TodoSummary): Recordset of summaries to populate.

        Example:
            summary.action_load_tasks()
        """
        task_model = self.env["todo.task"]
        for record in self:
            tasks = task_model.search(record._build_task_domain())
            todo_tasks = tasks.filtered(lambda t: t.state == TodoState.TODO.value)
            in_progress_tasks = tasks.filtered(
                lambda t: t.state == TodoState.IN_PROGRESS.value
            )
            done_tasks = tasks.filtered(lambda t: t.state == TodoState.DONE.value)

            lines = [
                f"- [{task.state}] {task.name}"
                for task in tasks
            ]
            record.write({
                "last_synced_at": fields.Datetime.now(),
                "total_count": len(tasks),
                "todo_count": len(todo_tasks),
                "in_progress_count": len(in_progress_tasks),
                "done_count": len(done_tasks),
                "task_ids": [(6, 0, tasks.ids)],
                "summary_text": "\n".join(lines) if lines else "No matching tasks.",
            })

    def action_open_source_tasks(self) -> dict:
        """Open the matched todo.task records in Todo App's list and form views.

        Parameters:
            self (TodoSummary): Single summary record.

        Returns:
            dict: Window action filtered to this summary's task_ids.

        Example:
            action = summary.action_open_source_tasks()
        """
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": f"Tasks: {self.name}",
            "res_model": "todo.task",
            "view_mode": "list,form",
            "domain": [("id", "in", self.task_ids.ids)],
        }
