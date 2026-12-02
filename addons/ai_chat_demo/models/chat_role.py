from enum import Enum


class ChatRole(str, Enum):
    """Author of a chat message, using the OpenAI/OpenRouter role names."""

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"

    @classmethod
    def selection(cls) -> list[tuple[str, str]]:
        """Return Odoo Selection field choices for chat roles.

        Example:
            role = fields.Selection(selection=ChatRole.selection())
        """
        labels = {
            cls.SYSTEM: "System",
            cls.USER: "You",
            cls.ASSISTANT: "AI",
        }
        return [(member.value, labels[member]) for member in cls]
