from odoo import api, fields, models

from .todo_priority import TodoPriority
from .todo_state import TodoState


class TodoTask(models.Model):
    """Represents a single task tracked in the Todo App."""

    _name = "todo.task"
    _description = "Todo Task"
    _order = "priority desc, deadline asc, id desc"

    name = fields.Char(string="Title", required=True)
    description = fields.Text(string="Notes")
    deadline = fields.Date(string="Deadline")
    priority = fields.Selection(
        selection=TodoPriority.selection(),
        string="Priority",
        default=TodoPriority.NORMAL.value,
        required=True,
    )
    state = fields.Selection(
        selection=TodoState.selection(),
        string="Status",
        default=TodoState.TODO.value,
        required=True,
    )
    user_id = fields.Many2one(
        comodel_name="res.users",
        string="Assignee",
        default=lambda self: self.env.user,
    )
    is_done = fields.Boolean(
        string="Done",
        compute="_compute_is_done",
        store=True,
    )

    @api.depends("state")
    def _compute_is_done(self) -> None:
        """Keep the boolean flag synchronized with the workflow state.

        Parameters:
            self (TodoTask): Recordset of todo tasks to compute.

        Example:
            task.state = TodoState.DONE.value
            assert task.is_done is True
        """
        for task in self:
            task.is_done = task.state == TodoState.DONE.value

    def action_start(self) -> None:
        """Move tasks to the in-progress state.

        Parameters:
            self (TodoTask): Recordset of tasks to start.

        Example:
            task.action_start()
        """
        self.write({"state": TodoState.IN_PROGRESS.value})

    def action_mark_done(self) -> None:
        """Move tasks to the completed state.

        Parameters:
            self (TodoTask): Recordset of tasks to mark complete.

        Example:
            task.action_mark_done()
        """
        self.write({"state": TodoState.DONE.value})

    def action_reset(self) -> None:
        """Reset tasks back to the initial todo state.

        Parameters:
            self (TodoTask): Recordset of tasks to reopen.

        Example:
            task.action_reset()
        """
        self.write({"state": TodoState.TODO.value})
