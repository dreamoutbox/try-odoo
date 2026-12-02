from odoo import api, fields, models
from odoo.exceptions import UserError

from .chat_role import ChatRole
from .openrouter_client import request_completion

API_KEY_PARAM = "ai_chat_demo.openrouter_api_key"
CHAT_TITLE_MAX_LENGTH = 40


class AiChat(models.Model):
    """A conversation between the current user and an LLM via OpenRouter."""

    _name = "ai.chat"
    _description = "AI chat"
    _order = "write_date desc, id desc"

    name = fields.Char(required=True, default="New chat")
    user_id = fields.Many2one("res.users", default=lambda self: self.env.user, required=True)
    system_prompt = fields.Text(default="You are a helpful assistant.")
    llm_model = fields.Char(string="Model")
    message_ids = fields.One2many("ai.chat.message", "chat_id")

    @api.model
    def get_allowed_models(self) -> list[str]:
        """Return model ids the admin allowed (Settings > AI Chat), in table order.

        Example: ["openai/gpt-4o-mini", "anthropic/claude-3.5-sonnet"]
        """
        allowed_models = self.env["ai.chat.allowed.model"].sudo().search([])
        return allowed_models.mapped("model_id")

    def send_message(self, text: str, llm_model: str) -> dict:
        """Store the user's text, ask the model, store and return the reply.

        Args:
            text: What the user typed.
            llm_model: Model id picked in the dropdown; must be in the allowed list.

        Returns:
            {"chat_name": current title, "reply": assistant text}

        Called from the OWL client with orm.call("ai.chat", "send_message", [[id], text, model]).
        """
        self.ensure_one()
        text = (text or "").strip()
        if not text:
            raise UserError("Type a message first.")
        if llm_model not in self.get_allowed_models():
            raise UserError(f"Model '{llm_model}' is not allowed. Ask an admin to add it in Settings.")
        api_key = self.env["ir.config_parameter"].sudo().get_param(API_KEY_PARAM)
        if not api_key:
            raise UserError("The OpenRouter API key is not set (Settings > AI Chat).")

        is_first_message = not self.message_ids
        self.env["ai.chat.message"].create(
            {"chat_id": self.id, "role": ChatRole.USER.value, "content": text}
        )
        reply = request_completion(api_key, llm_model, self._build_api_messages())
        self.env["ai.chat.message"].create(
            {"chat_id": self.id, "role": ChatRole.ASSISTANT.value, "content": reply}
        )
        self.llm_model = llm_model
        if is_first_message:
            self.name = text[:CHAT_TITLE_MAX_LENGTH]
        return {"chat_name": self.name, "reply": reply}

    def _build_api_messages(self) -> list[dict]:
        """Build the API payload: optional system prompt, then stored messages."""
        api_messages = []
        if self.system_prompt:
            api_messages.append({"role": ChatRole.SYSTEM.value, "content": self.system_prompt})
        for message in self.message_ids:
            api_messages.append({"role": message.role, "content": message.content})
        return api_messages
