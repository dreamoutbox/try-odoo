from odoo import fields, models

from .chat_role import ChatRole


class AiChatMessage(models.Model):
    """One message of a conversation; the full list is replayed to the LLM."""

    _name = "ai.chat.message"
    _description = "AI chat message"
    _order = "id"

    chat_id = fields.Many2one("ai.chat", required=True, ondelete="cascade", index=True)
    role = fields.Selection(selection=ChatRole.selection(), required=True)
    content = fields.Text(required=True)
