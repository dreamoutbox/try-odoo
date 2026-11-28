from odoo import fields, models


class TodoTask(models.Model):
    """Extends todo.task with time tracking and completion timestamps."""

    _inherit = "todo.task"

    estimated_hours = fields.Float(string="Estimated Hours", default=0.0)
    completed_at = fields.Datetime(string="Completed At", readonly=True)

    def action_mark_done(self) -> None:
        """Mark tasks done via todo_app and record the completion timestamp.

        Parameters:
            self (TodoTask): Recordset of tasks to mark complete.

        Example:
            task.action_mark_done()
            assert task.completed_at
        """
        super().action_mark_done()
        self.write({"completed_at": fields.Datetime.now()})

    def action_reset(self) -> None:
        """Reset tasks via todo_app and clear the completion timestamp.

        Parameters:
            self (TodoTask): Recordset of tasks to reopen.

        Example:
            task.action_reset()
            assert not task.completed_at
        """
        super().action_reset()
        self.write({"completed_at": False})
