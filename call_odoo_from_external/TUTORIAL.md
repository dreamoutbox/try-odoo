# Tutorial: Calling Odoo 18 from an External Python App (`/jsonrpc`)

This chapter demonstrates how an external Python application (outside Docker, with zero third-party dependencies) calls Odoo 18's **JSON-RPC API** (`POST /jsonrpc`) to perform CRUD operations on `todo.task` and generate a QR code PNG via `qr.code.item`.

## Architecture Overview

```text
call_odoo_from_external/
├── start.sh                 # Wrapper script (auto-generates a dev API key if ODOO_API_KEY is unset)
├── generate_dev_api_key.py  # Piped into `odoo shell` by start.sh to mint a 1-day RPC API key
├── main.py                  # Entry point running both demos
├── odoo_config.py           # Reads ODOO_URL, ODOO_DB, ODOO_USER, ODOO_API_KEY from env vars
├── odoo_model.py            # Enum of Odoo model technical names
├── odoo_method.py           # Enum of Odoo public model methods
├── odoo_api_error.py        # Typed exception for HTTP/RPC errors
├── odoo_client.py           # Stdlib urllib client for POST /jsonrpc (authenticate + execute_kw)
├── todo_demo.py             # Create, Read, Search, Update, Action, Delete on todo.task
├── qr_code_demo.py          # Creates qr.code.item and saves decoded PNG into output/
├── odoo_client_test.py      # Unit tests for request formatting and error handling
├── TUTORIAL.md              # This guide
└── ASK.md                   # Q&A on built-in Odoo ORM methods and routes
```

## How Odoo 18's JSON-RPC API Works

Every public method on an Odoo model is invoked through a single JSON-RPC endpoint:

```text
POST http://<host>:8069/jsonrpc
```

1. **Authenticate** (`service: "common"`, `method: "authenticate"`):
   Pass `[db, username, api_key, {}]` to obtain the numeric user ID (`uid`).
2. **Call Model Method** (`service: "object"`, `method: "execute_kw"`):
   Pass `[db, uid, api_key, model, method, positional_args, kwargs]`.
   - For recordset methods (`read`, `write`, `unlink`, `action_mark_done`), the first positional arg is `[<id>, ...]`.
   - For model-level methods (`create`, `search`, `search_read`), omit `ids` and pass method args in `positional_args` / `kwargs`.

## Step 1: Set Up an API Key from the Odoo Web UI

Odoo 18's `/jsonrpc` endpoint accepts your username plus an **RPC API Key** (recommended over raw password).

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

When reading a `fields.Binary` or `fields.Image` field (such as `qr_image` on `qr.code.item`) through `/jsonrpc`, Odoo does **not** return raw binary bytes — JSON cannot carry arbitrary binary data.

In Odoo 18, `fields.Binary` / `fields.Image` values are returned as a **base64-encoded string**:

```json
{
  "id": 7,
  "name": "External API QR Code",
  "qr_image": "iVBORw0KGgoAAAANSUhEUgAA..."
}
```

To save the file on the client side (see `call_odoo_from_external/qr_code_demo.py`):
1. Read `record["qr_image"]` (base64 string).
2. Decode with `base64.b64decode(encoded_image)`.
3. Verify the PNG magic bytes (`\x89PNG\r\n\x1a\n`) and write the bytes to disk (`call_odoo_from_external/output/qr_<id>.png`).

## Step 4: Run the Demo and Tests

Make sure the Odoo Docker stack is running (`./scripts/start.sh`), then run:

```bash
# Run end-to-end demo (auto-provisions a 1-day dev API key if ODOO_API_KEY is unset)
./call_odoo_from_external/start.sh

# Run unit tests (no live Odoo server needed)
python3 -m unittest discover -s call_odoo_from_external -p '*_test.py' -v
```
