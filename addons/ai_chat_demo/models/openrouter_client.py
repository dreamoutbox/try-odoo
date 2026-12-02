import requests

from odoo.exceptions import UserError

OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"
REQUEST_TIMEOUT_SECONDS = 60


def request_completion(api_key: str, model: str, messages: list[dict]) -> str:
    """Call OpenRouter's chat completions API and return the reply text.

    Args:
        api_key: OpenRouter key (sk-or-v1-...).
        model: OpenRouter model id, e.g. "openai/gpt-4o-mini".
        messages: Full conversation as [{"role": ..., "content": ...}, ...].

    Raises:
        UserError: On network failure, HTTP error, or an unexpected payload,
            so the user sees a readable message instead of a traceback.

    Example:
        reply = request_completion(key, "openai/gpt-4o-mini",
                                   [{"role": "user", "content": "Hi"}])
    """
    try:
        response = requests.post(
            OPENROUTER_CHAT_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": model, "messages": messages},
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]
    except requests.RequestException as error:
        raise UserError(f"OpenRouter request failed: {error}") from error
    except (KeyError, IndexError, ValueError) as error:
        raise UserError(f"Unexpected OpenRouter response: {error}") from error
