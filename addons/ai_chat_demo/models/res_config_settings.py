from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    """Settings page fields (Settings > AI Chat)."""

    _inherit = "res.config.settings"

    ai_chat_demo_api_key = fields.Char(
        string="OpenRouter API key",
        config_parameter="ai_chat_demo.openrouter_api_key",
    )
    # Placeholder carrier for the `ai_chat_allowed_models` widget. The widget
    # reads and writes ai.chat.allowed.model rows itself, so this value is unused.
    ai_chat_demo_allowed_models_widget = fields.Char()
