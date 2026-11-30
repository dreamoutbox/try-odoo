# Tutorial: Calling Odoo 20 from an External Python App (`/json/2`)

This chapter demonstrates how an external Python application (outside Docker, with zero third-party dependencies) calls Odoo 20's **External JSON-2 API** to perform CRUD operations on `todo.task` and generate a QR code PNG via `qr.code.item`.

## Architecture Overview

```text
call_odoo_from_external/
├── start.sh                 # Wrapper script (auto-generates a dev API key if ODOO_API_KEY is unset)
├── generate_dev_api_key.py  # Piped into `odoo shell` by start.sh to mint a 1-day RPC API key
├── main.py                  # Entry point running both demos
├── odoo_config.py           # Reads ODOO_URL, ODOO_DB, ODOO_API_KEY from env vars
├── odoo_model.py            # Enum of Odoo model technical names
├── odoo_method.py           # Enum of Odoo public model methods
├── odoo_api_error.py        # Typed exception for HTTP/RPC errors
├── odoo_client.py           # Stdlib urllib client for POST /json/2/<model>/<method>
├── todo_demo.py             # Create, Read, Search, Update, Action, Delete on todo.task
├── qr_code_demo.py          # Creates qr.code.item and saves decoded PNG into output/
├── odoo_client_test.py      # Unit tests for request formatting and error handling
├── TUTORIAL.md              # This guide
└── ASK.md                   # Q&A on built-in Odoo ORM methods and routes
```

## How Odoo 20's External JSON-2 API Works

Every public method on an Odoo model is exposed via a single pattern:

```text
POST http://<host>:8069/json/2/<model>/<method>
```

Required HTTP headers:
- `Authorization: Bearer <API_KEY>`
- `Content-Type: application/json`
- `X-Odoo-Database: <db_name>` (recommended always; required when multiple databases exist)

Request body:
- JSON object containing the method's keyword arguments.
- For recordset methods (`read`, `write`, `unlink`, custom actions like `action_mark_done`), include `"ids": [<id>, ...]`.
- For model-level methods (`create`, `search`, `search_read`), omit `ids`.

## Step 1: Set Up an API Key from the Odoo Web UI

Odoo 20's `/json/2` endpoint requires **Bearer API Key** authentication (username/password is not accepted on `/json/2`).

To create an API key manually in the web UI:
1. Open Odoo at `http://localhost:8069` and sign in (default local dev credentials: `admin` / `admin`).
2. Click your **user avatar** in the top-right corner and select **My Profile** (or **Preferences**).
3. Open the **Account Security** tab.
4. Scroll to **API Keys** and click **New API Key**.
5. Confirm your password when prompted.
6. Enter a description (for example `external-api-demo`), choose a duration, and click **Generate Key**.
7. Copy the key immediately — Odoo only displays it once.

Then pass it to the wrapper script:

```bash
ODOO_URL=http://localhost:8069 \
ODOO_DB=odoo_dev \
ODOO_API_KEY="paste-your-key-here" \
./call_odoo_from_external/start.sh
```

## Step 2: Generating an API Key Automatically (Local Dev / CI)

For local development or automated integration tests where clicking through the web UI is inconvenient, you can mint an RPC-scoped API key programmatically using Odoo's internal `res.users.apikeys` model via `odoo shell`.

See `call_odoo_from_external/generate_dev_api_key.py`:

```python
from datetime import datetime, timedelta

admin = env.ref("base.user_admin")
api_key = env["res.users.apikeys"].with_user(admin)._generate(
    scope="rpc",
    name="external-api-demo",
    expiration_date=datetime.now() + timedelta(days=1),
)
env.cr.commit()
print(f"GENERATED_ODOO_API_KEY={api_key}")
```

`call_odoo_from_external/start.sh` uses this automatically when `ODOO_API_KEY` is not set:
1. Pipes `generate_dev_api_key.py` into `docker compose exec -T odoo odoo shell -d odoo_dev --no-http --log-level=error`.
2. Extracts the `GENERATED_ODOO_API_KEY=...` line and exports `ODOO_API_KEY`.
3. Runs `python3 call_odoo_from_external/main.py`.

> **Security note:** Auto-generating keys via `odoo shell` requires direct container/host access and is intended only for local development or CI test environments. In production, always create scoped, time-limited API keys per integration and inject them via a secret manager.

## Step 3: Binary and Image Fields Are Returned as Base64

When reading a `fields.Binary` or `fields.Image` field (such as `qr_image` on `qr.code.item`) through `/json/2`, Odoo does **not** return raw binary bytes — JSON cannot carry arbitrary binary data.

In Odoo 20, `fields.Binary` / `fields.Image` values are serialized as a JSON object containing a **base64-encoded string** and the filename:

```json
{
  "id": 7,
  "name": "External API QR Code",
  "qr_image": {
    "filename": "qr-7.png",
    "content": "iVBORw0KGgoAAAANSUhEUgAA..."
  }
}
```

To save the file on the client side (see `call_odoo_from_external/qr_code_demo.py`):
1. Read `record["qr_image"]["content"]` (base64 string) and `record["qr_image"]["filename"]`.
2. Decode with `base64.b64decode(content)`.
3. Verify the PNG magic bytes (`\x89PNG\r\n\x1a\n`) and write the bytes to disk (`call_odoo_from_external/output/qr-<id>.png`).

## Step 4: Run the Demo and Tests

Make sure the Odoo Docker stack is running (`./scripts/start.sh`), then run:

```bash
# Run end-to-end demo (auto-provisions a 1-day dev API key if ODOO_API_KEY is unset)
./call_odoo_from_external/start.sh

# Run unit tests (no live Odoo server needed)
python3 -m unittest discover -s call_odoo_from_external -p '*_test.py' -v
```
