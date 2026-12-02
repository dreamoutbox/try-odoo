from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tests.common import TransactionCase

from ..models.chat_role import ChatRole

CLIENT_PATH = "odoo.addons.ai_chat_demo.models.ai_chat.request_completion"
ALLOWED_MODEL = "test/model"


class TestAiChat(TransactionCase):
    """Chat flow tests with the OpenRouter call mocked out."""

    def setUp(self):
        super().setUp()
        params = self.env["ir.config_parameter"].sudo()
        params.set_param("ai_chat_demo.openrouter_api_key", "sk-or-test")
        allowed_model = self.env["ai.chat.allowed.model"]
        allowed_model.search([]).unlink()
        allowed_model.create([
            {"model_id": ALLOWED_MODEL, "sequence": 1},
            {"model_id": "other/model", "sequence": 2},
        ])
        self.chat = self.env["ai.chat"].create({})

    def test_allowed_models_follow_table_order(self):
        self.assertEqual(self.env["ai.chat"].get_allowed_models(), [ALLOWED_MODEL, "other/model"])

    def test_send_stores_both_turns_and_titles_chat(self):
        with patch(CLIENT_PATH, return_value="Hi there") as mocked:
            result = self.chat.send_message("Hello", ALLOWED_MODEL)

        self.assertEqual(result["reply"], "Hi there")
        self.assertEqual(
            self.chat.message_ids.mapped("role"), [ChatRole.USER.value, ChatRole.ASSISTANT.value]
        )
        self.assertEqual(self.chat.name, "Hello")
        self.assertEqual(self.chat.llm_model, ALLOWED_MODEL)
        sent = mocked.call_args.args[2]
        self.assertEqual(sent[0]["role"], ChatRole.SYSTEM.value)
        self.assertEqual(sent[-1]["content"], "Hello")

    def test_empty_text_raises(self):
        with self.assertRaises(UserError):
            self.chat.send_message("  ", ALLOWED_MODEL)

    def test_disallowed_model_raises(self):
        with self.assertRaises(UserError):
            self.chat.send_message("Hello", "evil/model")

    def test_missing_key_raises(self):
        self.env["ir.config_parameter"].sudo().set_param("ai_chat_demo.openrouter_api_key", "")
        with self.assertRaises(UserError):
            self.chat.send_message("Hello", ALLOWED_MODEL)
