# External API Q&A

## Q1: Are `/create`, `/search_read`, `/write`, `/unlink` built-in routes from Odoo? Why aren't they defined in `addons/todo_app/models/todo_task.py`?

**Yes — they are inherited automatically from `models.Model`.**

In `addons/todo_app/models/todo_task.py`, the class declares:

```python
class TodoTask(models.Model):
    _name = "todo.task"
```

Because `TodoTask` inherits from `odoo.models.Model` (which inherits from `BaseModel`), it automatically gets all of Odoo's standard ORM methods — `create`, `read`, `search`, `search_read`, `write`, `unlink`, etc. — without you writing a single line for them.

And Odoo 20's `rpc` module registers **one generic dynamic HTTP route**:

```text
POST /json/2/<__model__>/<__method__>
```

When you call `POST /json/2/todo.task/create`, Odoo looks up the model `env["todo.task"]`, checks that `create` is a public method (not starting with `_` and not marked `@api.private`), checks your user's `ir.access` permissions, and invokes it.

That is also why custom public methods you write on `TodoTask` — such as `action_start`, `action_mark_done`, and `action_reset` — are immediately callable at `/json/2/todo.task/action_mark_done` without writing any controller code.

---

## Q2: Are there more built-in methods/routes like this? How should a developer remember them easily?

Yes. Every `models.Model` exposes a small core set of public ORM methods over `/json/2/<model>/<method>`.

### The Core Built-in Methods (Mental Model: 4 Groups)

Instead of memorizing dozens of methods, group them into **4 simple categories**:

1. **CRUD (Create / Read / Update / Delete)**
   - `create` (`vals_list=[{...}]`) — insert one or more records, returns `[id, ...]`
   - `read` (`ids=[...]`, `fields=[...]`) — fetch fields for known IDs
   - `write` (`ids=[...]`, `vals={...}`) — update fields on known IDs
   - `unlink` (`ids=[...]`) — delete known IDs

2. **Query / Search**
   - `search` (`domain=[...]`, `limit=...`, `offset=...`, `order=...`) — returns matching IDs
   - `search_read` (`domain=[...]`, `fields=[...]`, `limit=...`) — search + read in one round-trip (most common)
   - `search_count` (`domain=[...]`) — returns integer count of matching records
   - `read_group` / `formatted_read_group` — SQL `GROUP BY` aggregations

3. **Utilities / Introspection**
   - `fields_get` (`allfields=[...]`, `attributes=[...]`) — inspect field types, labels, selection options
   - `default_get` (`fields_list=[...]`) — fetch default values for new records
   - `copy` (`ids=[...]`, `default={...}`) — duplicate a record

4. **Your Model's Own Public Methods**
   - Any method on your model that does **not** start with `_` (e.g. `action_start`, `action_mark_done`, `action_reset` on `todo.task`).

### How to Remember and Discover Them Easily

1. **You only need 5 methods for 90% of work:**
   `create`, `search_read`, `read`, `write`, `unlink` — plus any `action_*` button methods defined on the model.
2. **Use Odoo 20's built-in interactive API docs (`/doc`)**:
   Odoo 20 ships with an API documentation browser right inside your running instance:
   - Open `http://localhost:8069/doc` (or directly `http://localhost:8069/doc/todo.task`) while logged in.
   - It lists every model, field, public method, parameter signature, and generates copy-pasteable `/json/2` request examples.
   - Programmatically, you can also query `GET /doc-bearer/<model>.json` with your Bearer token.
3. **Rule of thumb for the URL**:
   If you can call `env["<model>"].<method>(...)` in Python and `<method>` does not start with `_`, then `POST /json/2/<model>/<method>` works with the same keyword arguments in JSON.

---

## Q3: Can we call a self-hosted Odoo server with admin username and password over HTTP to mint an API key (without injecting a helper script into Docker), e.g., in production?

**Technically yes over pure HTTP, but it is not recommended for production.**

### Option 1: Pure HTTP with username + password (works only if 2FA is disabled)

Odoo 20 does not expose a dedicated "exchange password for API key" endpoint on `/json/2` because minting a key (`res.users.apikeys.description.make_key`) is protected by `@check_identity`.

You can replicate the 4 internal web-client HTTP requests the browser makes:
1. `POST /web/session/authenticate` (`db`, `login`, `password`) -> returns a `session_id` cookie.
2. `POST /web/session/identity/check` (with that cookie) -> confirms the password to satisfy `@check_identity`.
3. `POST /web/dataset/call_kw/res.users.apikeys.description/create` -> creates the key request (`name`, `duration`).
4. `POST /web/dataset/call_kw/res.users.apikeys.description/make_key` -> returns `result.context.default_key` (the new Bearer API key).

**Why this is discouraged in production:**
- **Defeats the security purpose of API keys**: The external app still holds the raw admin password. If compromised, an attacker gets full admin login rather than a single revocable key.
- **Breaks with 2FA/MFA**: Production admin accounts should have 2FA enabled, which blocks automated `/web/session/identity/check`.
- **Relies on internal web-client routes**: `/web/dataset/call_kw` and `/web/session/identity/check` are internal web routes rather than a versioned external API contract like `/json/2`.

### Option 2: Recommended Production Pattern

1. **Create a dedicated service user** in Odoo (not `admin`) with the minimum `ir.access` permissions required by the external integration.
2. **Mint the API key once** via the Odoo Web UI (`My Profile -> Account Security -> New API Key`) with an expiration date (e.g., 90 days or 1 year).
3. **Store only `ODOO_API_KEY` in a secret manager** (Vault, AWS Secrets Manager, Kubernetes Secret, etc.) and inject it as an environment variable.
4. **Rotate on schedule** by generating a new key, updating the secret, and revoking the old key.

If true automated machine-to-machine token exchange is required on a self-hosted Odoo server, add a small custom Odoo controller that verifies an OAuth2 client secret or signed JWT and calls `env["res.users.apikeys"].with_user(service_user)._generate(...)`.
