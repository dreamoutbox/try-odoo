# AI / LLM Integration in Odoo

## Short answer

Yes, but it depends on the version.

| Version | What exists |
|---|---|
| Odoo 17 / 18 (this repo: 18) | No general LLM framework. Only a few built-in features that call Odoo's hosted service (ChatGPT in the HTML editor, website AI page generation). Classic ML (e.g. CRM lead scoring) is not an LLM. |
| Odoo 19+ | Official `ai` modules: AI agents, prompts, tools/actions on records, RAG over documents, provider keys (OpenAI / Google). Mostly Enterprise. Check the Odoo 19 docs for the exact module list. |
| Any version | Custom or OCA modules that call an LLM HTTP API from Python. |

## How Odoo usually does it

### 1. Built-in features: proxy through Odoo's IAP service

Verified in this repo's `odoo:18` image:

- `html_editor/static/src/main/chatgpt/chatgpt_dialog.js` is the UI (the "ChatGPT" button in the HTML field toolbar).
- `html_editor/controllers/main.py` and `web_editor/controllers/main.py` are the server routes. They define `DEFAULT_OLG_ENDPOINT = 'https://olg.api.odoo.com'`.
- `website/models/website.py` uses the same endpoint to generate website text.

Flow:

```
Browser (editor dialog)
  -> Odoo controller (JSON route)
    -> IAP call with the database's IAP account/credits
      -> olg.api.odoo.com (Odoo-hosted, calls the LLM)
    <- generated text
  <- inserted into the HTML field
```

The user does not enter an OpenAI key. Usage is billed as IAP credits. The endpoint can be overridden with an `ir.config_parameter` (`web_editor.olg_api_endpoint`, `website.olg_api_endpoint`). It does not work on a local DB without IAP credits.

### 2. Odoo 19 `ai` framework (the official direction)

- Provider API keys are stored in system parameters or settings (OpenAI, Gemini).
- An "agent" is a record: system prompt, model, topics, and tools (for example search a record, create a record, call a server action).
- Chat runs through the Discuss UI. The server builds the message list and tool schemas, calls the provider, executes the tool calls against the ORM (with the user's access rights), and loops.
- RAG: attachments are chunked and embedded into pgvector. This is why the Odoo 19 Docker image/Postgres needs the `vector` extension.

### 3. Custom pattern (what you build on 18)

The same architecture, minimal version:

1. Store the API key and model in `ir.config_parameter` (not in code, not in git).
2. A model method calls the LLM with `requests` (or the provider SDK listed in `requirements.txt`).
3. Expose it as a button/server action, a controller, or a cron job.
4. For slow calls, use the background-task pattern from `addons/async_task_demo` so the request does not block.
5. Run the ORM operations as the current user (no `sudo()`) so access rules still apply.

## Minimal example module (Odoo 18)

`addons/llm_demo/__manifest__.py`

```python
{
    "name": "LLM Demo",
    "version": "18.0.1.0.0",
    "depends": ["base"],
    "data": ["views/llm_prompt_views.xml"],
    "license": "LGPL-3",
}
```

`addons/llm_demo/models/llm_prompt.py`

```python
import requests
from odoo import fields, models
from odoo.exceptions import UserError

LLM_TIMEOUT_SECONDS = 60


class LlmPrompt(models.Model):
    _name = "llm.prompt"
    _description = "LLM prompt and answer"

    prompt = fields.Text(required=True)
    answer = fields.Text(readonly=True)

    def action_ask(self):
        """Send `prompt` to an OpenAI-compatible chat API and store the answer.

        Config keys (Settings > Technical > System Parameters):
          llm.api_url  e.g. https://api.openai.com/v1/chat/completions
          llm.api_key  secret key
          llm.model    e.g. gpt-4o-mini
        """
        params = self.env["ir.config_parameter"].sudo()
        api_url = params.get_param("llm.api_url")
        api_key = params.get_param("llm.api_key")
        model = params.get_param("llm.model")
        if not (api_url and api_key and model):
            raise UserError("Set llm.api_url, llm.api_key and llm.model first.")

        for record in self:
            response = requests.post(
                api_url,
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": record.prompt}],
                },
                timeout=LLM_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            record.answer = response.json()["choices"][0]["message"]["content"]
```

`addons/llm_demo/views/llm_prompt_views.xml`

```xml
<odoo>
  <record id="llm_prompt_view_form" model="ir.ui.view">
    <field name="name">llm.prompt.form</field>
    <field name="model">llm.prompt</field>
    <field name="arch" type="xml">
      <form>
        <header>
          <button name="action_ask" type="object" string="Ask" class="btn-primary"/>
        </header>
        <sheet>
          <field name="prompt"/>
          <field name="answer"/>
        </sheet>
      </form>
    </field>
  </record>
  <record id="llm_prompt_action" model="ir.actions.act_window">
    <field name="name">LLM Prompts</field>
    <field name="res_model">llm.prompt</field>
    <field name="view_mode">list,form</field>
  </record>
  <menuitem id="llm_prompt_menu" name="LLM Demo" action="llm_prompt_action"/>
</odoo>
```

Also needed: `models/__init__.py` (`from . import llm_prompt`), `__init__.py` (`from . import models`), and `security/ir.model.access.csv` with an access line for `llm.prompt`.

Install and test:

```bash
docker compose exec -T odoo odoo -d odoo_dev -i llm_demo --http-port=8070 --stop-after-init
docker compose restart odoo
```

Then set the three system parameters, open the LLM Demo menu, write a prompt and click Ask.

## Going further (tool calling)

To make the LLM act on Odoo data, copy what the Odoo 19 agents do:

1. Describe tools as JSON schemas (for example `search_partner(name)`).
2. Send them with the request; if the response contains `tool_calls`, run each one through the ORM as the current user.
3. Append the results as `tool` messages and call the LLM again until it returns plain text.
4. Keep an allow-list of tools and models, and log each call.

## Gotchas

- Calls take seconds: never hold a DB transaction open for long; use async/cron for batch work.
- Keep keys out of the repo (`TEMPLATE.env` / system parameters only).
- Sending record data to a third-party LLM is a privacy decision; send only needed fields.
- Existing options so you do not reinvent: OCA `ai` repository modules, and community connectors for OpenAI, Ollama (local models) and Claude.
