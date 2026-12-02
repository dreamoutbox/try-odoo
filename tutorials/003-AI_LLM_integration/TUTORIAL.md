# ChatGPT-style AI Web Chat in Odoo 18 with OpenRouter

Module: `addons/ai_chat_demo`. Background on how Odoo does AI: [README.md](README.md).

## What it does

- Left sidebar: your chats (newest first), "+ New chat", delete on hover.
- Right side: chat bubbles (you on the right, AI on the left), auto-scroll, "Thinking..." indicator.
- Bottom input box with a **model dropdown** and Send button. Enter sends, Shift+Enter adds a new line.
- **Settings > AI Chat** (`/odoo/settings`) has two sections: **OpenRouter** (API key) and **Allowed models** (a table with an x to remove a row and, as the last row, an input box plus **Add model** button; Enter also adds). Defaults: `google/gemma-4-26b-a4b-it:free`, `google/gemma-4-31b-it:free`, `nvidia/nemotron-3.5-lightning:free`, `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free`.

```
OWL client action (browser)
  -> orm.call("ai.chat", "send_message", [[id], text, model])
       -> check model is in the allowed list, check key exists
       -> store user message
       -> POST openrouter.ai/api/v1/chat/completions (full history)
       -> store assistant message, auto-title chat on first message
  <- {chat_name, reply}  -> bubble appended
```

## Module layout

| File | Responsibility |
|---|---|
| `models/chat_role.py` | `ChatRole` enum (system/user/assistant) |
| `models/openrouter_client.py` | One HTTP call, errors turned into `UserError` |
| `models/ai_chat_message.py` | Stored message (`role`, `content`) |
| `models/ai_chat.py` | Conversation, `get_allowed_models`, `send_message` |
| `models/ai_chat_allowed_model.py` | One row per allowed model id (unique, ordered) |
| `models/res_config_settings.py` | API key parameter plus a placeholder field for the table widget |
| `static/src/js/allowed_models_field.js` + `xml/allowed_models_field.xml` | Custom field widget: table + input row, saves each add/remove immediately via RPC |
| `views/res_config_settings_views.xml` | The "AI Chat" block on the Settings page |
| `views/ai_chat_actions.xml`, `ai_chat_menus.xml` | Client action (tag `ai_chat_demo.chat_client`) and top-level menu |
| `static/src/js/ai_chat_app.js` | OWL component: state, loading, sending |
| `static/src/xml/ai_chat_app.xml` | Template: sidebar, bubbles, composer |
| `static/src/scss/ai_chat.scss` | Layout and colors (fixed colors plus `$o-brand-primary`; Odoo 18 does not define the Bootstrap 5.3 `--bs-*-bg` variables, which made bubbles invisible) |
| `security/*` | Access rights plus a record rule: users only see their own chats |
| `tests/test_ai_chat.py` | Server-side tests with the API call mocked |

## Setup

```bash
docker compose exec -T odoo odoo -d odoo_dev -u ai_chat_demo --http-port=8070 --stop-after-init
docker compose restart odoo
```

1. Open http://localhost:8069/odoo/settings (admin), scroll to **AI Chat**.
2. Paste the OpenRouter key, edit the Allowed models table if needed, click Save.
3. Open the **AI Chat** app from the main menu.

Notes:
- The allowed-models table is a custom widget, not a standard x2many list. Add/remove is saved immediately (no Save needed) and the form never turns dirty, which avoids the "Unsaved changes" dialog. Trade-off: no drag-to-reorder; rows keep insertion order.
- The old system parameters `ai_chat_demo.model` and `ai_chat_demo.allowed_models` are no longer used and can be deleted.
- Only admins can open this settings block, and normal users cannot read system parameters, so the key is not exposed to them.

## Key design points

- **Allowed list is enforced on the server.** The dropdown is only a convenience; `send_message` rejects any model not in the list, so a crafted RPC cannot use other models.
- **Lazy chat creation.** A chat record is created on the first Send, so "New chat" never leaves empty chats.
- **Stateless API, stateful chat.** The full history plus the system prompt is sent each turn.
- **XSS-safe rendering.** Message text is shown with `t-esc` (escaped by OWL); no raw HTML is used.
- **Clean failure.** If the call fails, the server transaction rolls back (no half-saved turn), and the UI removes the optimistic bubble and restores your text.

## Tests

```bash
docker compose exec -T odoo odoo -d odoo_dev -u ai_chat_demo --test-tags /ai_chat_demo --http-port=8070 --stop-after-init
```

5 tests, 0 failures: allowed-list order, both turns stored and chat titled, empty text, disallowed model, missing key. The OWL UI and the settings widget have no automated test.

## Limitations and next steps

- Not verified in a browser or against the live OpenRouter API yet; only the server tests were run. Do one real send after setting the key.
- Requests block until the model answers (60 s timeout). For slow models use the `addons/async_task_demo` pattern with bus notifications.
- No streaming, no Markdown/code rendering, no rename of chats, no per-chat system prompt UI (the field exists).
- Tool calling (letting the model read or create Odoo records) is the next step; see "Going further" in the README.
