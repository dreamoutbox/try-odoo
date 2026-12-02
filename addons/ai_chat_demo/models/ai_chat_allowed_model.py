from odoo import fields, models


class AiChatAllowedModel(models.Model):
    """An OpenRouter model id users may pick in the chat dropdown."""

    _name = "ai.chat.allowed.model"
    _description = "AI chat allowed model"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    model_id = fields.Char(string="Model id", required=True)

    _sql_constraints = [
        ("model_id_unique", "unique(model_id)", "This model id is already in the list."),
    ]
