# Odoo 18 Module Development Tutorial (Todo App)

A minimal, working example showing how to run **Odoo 18** with **PostgreSQL 18** (plus **Adminer** for DB inspection) in Docker Compose and build custom Odoo modules from scratch. See [MIGRATION_20_TO_18.md](MIGRATION_20_TO_18.md) for notes on migrating this repository from Odoo 20 to Odoo 18.

## Prerequisites

- Docker and Docker Compose (`docker compose version`)

## Project Structure

```text
.
├── docker-compose.yml              # Odoo 18 + PostgreSQL 18 stack
├── config/
│   └── odoo.conf                   # Odoo server configuration
├── scripts/
│   ├── start.sh                    # Start the Docker Compose stack
│   └── stop.sh                     # Stop the stack (--clean wipes volumes)
└── addons/
    └── todo_app/                   # Custom Odoo 18 module
        ├── __init__.py             # Python package entry point
        ├── __manifest__.py         # Module metadata and load order
        ├── models/
        │   ├── __init__.py
        │   ├── todo_state.py       # Enum for task workflow states
        │   ├── todo_priority.py    # Enum for task priority levels
        │   └── todo_task.py        # ORM model (todo.task) and actions
        ├── security/
        │   └── ir.model.access.csv # Model access control rules (ACLs)
        ├── views/
        │   ├── todo_task_views.xml # List, form, search views + window action
        │   └── todo_menus.xml      # Navigation menus
        └── tests/
            ├── __init__.py
            └── test_todo_task.py   # Odoo TransactionCase unit tests
```

## 1. Start and Stop the Server

Start Odoo 18 and PostgreSQL 18:

```bash
./scripts/start.sh
```

Stop the containers (keeps database data):

```bash
./scripts/stop.sh
```

Stop the containers and wipe all database/filestore volumes for a fresh start:

```bash
./scripts/stop.sh --clean
```

Follow server logs at any time:

```bash
docker compose logs -f odoo
```

Inspect PostgreSQL tables via Adminer at `http://localhost:8080` (**System**: `PostgreSQL`, **Server**: `db`, **Username**: `odoo`, **Password**: `odoo`, **Database**: `odoo_dev`).

## 2. Create a Database and Install `todo_app`

### Option A: Using the Web UI

1. Open `http://localhost:8069`.
2. On the Database Manager page, create a database:
   - **Master Password**: `admin` (defined in `config/odoo.conf`)
   - **Database Name**: `odoo_dev`
   - **Email / Password**: choose any credentials for your local admin user
3. After logging in, enable **Developer Mode**:
   - Open **Settings** -> scroll to the bottom -> click **Activate the developer mode**.
4. Open **Apps** -> click **Update Apps List** -> confirm **Update**.
5. Clear the default **Apps** search filter if needed, search for **Todo App**, and click **Activate**.
6. Open the **Todo** app from the top-left app switcher to create and manage tasks.

### Option B: Using the CLI (Fastest for Development)

Initialize a database and install `todo_app` in one command:

```bash
docker compose exec odoo odoo -d odoo_dev -i todo_app --without-demo=all --no-http --stop-after-init
```

Then open `http://localhost:8069` and sign in with the default admin credentials (`admin` / `admin`).

## 3. How an Odoo 18 Module Works

Every Odoo module is a Python package placed inside an addons directory (`./addons`, mounted to `/mnt/extra-addons` in the container).

### Manifest (`addons/todo_app/__manifest__.py`)

Declares the module's name, version (`18.0.1.0.0`), dependencies (`["base"]`), and the ordered list of data files Odoo loads when installing or upgrading the module:

- `security/ir.model.access.csv` is loaded first so users have permission to read/write the model before views reference it.
- `views/todo_task_views.xml` defines the views and window action (`action_todo_task`).
- `views/todo_menus.xml` attaches menu items to `action_todo_task`.

### ORM Model (`addons/todo_app/models/todo_task.py`)

Odoo models inherit from `models.Model`:

- `_name = "todo.task"` creates the PostgreSQL table `todo_task`.
- Fields (`Char`, `Text`, `Date`, `Selection`, `Many2one`, `Boolean`) define database columns and UI metadata.
- `@api.depends("state")` recomputes `is_done` automatically whenever `state` changes.
- `action_start`, `action_mark_done`, and `action_reset` are Python methods invoked directly by `<button type="object" .../>` elements in the form view.

### Security (`addons/todo_app/security/ir.model.access.csv`)

Odoo denies access to custom models by default until an access rule is defined. `ir.model.access.csv` grants internal users (`base.group_user`) read/write/create/unlink permissions (`1,1,1,1`) on `todo.task`.

### Views and Menus (`addons/todo_app/views/`)

- **List view (`<list>`)**: Odoo 18 uses `<list>` (replacing the legacy `<tree>` tag) with `widget="badge"` and `decoration-*` expressions for status styling.
- **Form view (`<form>`)**: Uses `<header>` for workflow buttons and a `widget="statusbar"` field, plus modern `invisible="..."` expressions (instead of legacy `attrs`).
- **Search view (`<search>`)**: Adds quick filters (`Open`, `Done`, `My Tasks`) and group-by options (`Status`, `Assignee`).
- **Action & Menus**: `ir.actions.act_window` connects the model to its `list,form` views, and `<menuitem>` exposes the app in the top navigation bar.

## 4. Day-to-Day Development Workflow

`docker-compose.yml` starts Odoo with `--dev=reload,xml`:

- **XML view changes**: Refresh the browser to see template/view updates immediately.
- **Python model changes**: Odoo reloads Python automatically when files change. If you add/rename fields, update `ir.model.access.csv`, or modify `__manifest__.py`, upgrade the module so Odoo applies schema and data changes:

```bash
docker compose exec odoo odoo -d odoo_dev -u todo_app --no-http --stop-after-init
```

## 5. Running Module Unit Tests

`addons/todo_app/tests/test_todo_task.py` uses Odoo's `TransactionCase` to test task defaults and workflow transitions. Run the test suite inside the container:

```bash
docker compose exec odoo odoo -d odoo_dev -u todo_app --test-enable --test-tags /todo_app --http-port=8070 --stop-after-init
```

## 6. File Upload Addon Example (`addons/file_upload_demo`)

`addons/file_upload_demo` demonstrates both standard Odoo 18 file-upload patterns:

- **Single file upload**: `fields.Binary(attachment=True)` paired with a filename `fields.Char` and `<field name="file_data" filename="file_name" widget="binary"/>`. Decodes base64 `bytes` via `base64.b64decode(record.file_data)` to compute byte size and enforce a 5 MB size limit plus an extension allowlist (`AllowedExtension`).
- **Multiple file upload**: `fields.Many2many("ir.attachment")` rendered with `widget="many2many_binary"`.

Install and run its unit tests:

```bash
docker compose exec odoo odoo -d odoo_dev -i file_upload_demo --without-demo=all --test-enable --test-tags /file_upload_demo --http-port=8070 --stop-after-init
```

## 7. Extending Another Addon (`addons/todo_app_ext`)

`addons/todo_app_ext` depends on `todo_app` (`"depends": ["todo_app"]`) and modifies it without editing any files inside `addons/todo_app/`:

- **Model inheritance (`_inherit = "todo.task"`)**: Adds `estimated_hours` and `completed_at` fields, and overrides `action_mark_done` / `action_reset` using `super()`.
- **View inheritance (`inherit_id` + `<xpath>`)**: Injects the new fields into `todo_app`'s existing list and form views.
- **Cross-addon data modification (`data/todo_task_data.xml`)**: Updates `todo_app.action_todo_task` by its full XML ID and seeds a sample `todo.task` record inside `<data noupdate="1">`.

Install and run its unit tests:

```bash
docker compose exec odoo odoo -d odoo_dev -i todo_app_ext --without-demo=all --test-enable --test-tags /todo_app_ext --http-port=8070 --stop-after-init
```

## 8. Standalone App Reading Another App's Data (`addons/todo_dashboard`)

`addons/todo_dashboard` is a standalone app (`"application": True`) with its own read-only views, top-level **Todo Dashboard** menu (**All Tasks**, **Open Tasks**, **High Priority**), and stateless `AbstractModel` (`todo.dashboard.service`) that loads live data directly from `todo_app`'s `todo.task` model without creating duplicate tables:

- **`get_tasks(state, priority)` / `get_task_counts()`**: Query live `todo.task` records and counts via `self.env["todo.task"]`.
- **`action_open_tasks(title, domain)`**: Invoked by server actions on the dashboard menus to open live `todo.task` records using `todo_dashboard`'s own list and search views.

Install and run its unit tests:

```bash
docker compose exec odoo odoo -d odoo_dev -i todo_dashboard --without-demo=all --test-enable --test-tags /todo_dashboard --http-port=8070 --stop-after-init
```

## 9. Using External Python Packages (`addons/qr_code_demo`)

`addons/qr_code_demo` is a standalone app (`"application": True`) that calls the external `qrcode` Python package to render PNG QR codes directly in Odoo views:

- **`requirements.txt` & `Dockerfile`**: Extends `odoo:18` and installs `qrcode` with `pip3` (`./scripts/start.sh` runs `docker compose up -d --build`).
- **`__manifest__.py`**: Declares `"external_dependencies": {"python": ["qrcode"]}` so Odoo verifies the package before activating the module.
- **`qr.code.item` model**: Uses `qrcode.QRCode` to render a PNG and stores base64-encoded bytes in `fields.Image`.

Install and run its unit tests:

```bash
docker compose exec odoo odoo -d odoo_dev -i qr_code_demo --without-demo=all --test-enable --test-tags /qr_code_demo --http-port=8070 --stop-after-init
```

## 10. Calling Rust Heavy Compute via FFI (`addons/rust_compute_demo`)

`addons/rust_compute_demo` is a standalone app (`"application": True`) that calls a compiled Rust shared library (`libodoo_rust_compute.so`) from Odoo via Python's `ctypes` FFI and benchmarks it against pure Python:

- **Rust library (`rust/compute_ffi/`)**: Compiles a `cdylib` exporting C-ABI functions (`count_primes`, `sum_of_squares_mod`) in a `rust:1-slim` Docker builder stage (`cargo test --release && cargo build --release`) and copies only the `.so` binary into `/usr/local/lib/`.
- **Python FFI bridge (`addons/rust_compute_demo/models/rust_ffi_bridge.py`)**: Loads `/usr/local/lib/libodoo_rust_compute.so` with `ctypes.CDLL` and declares explicit `argtypes` / `restype`.
- **Odoo UI (`rust.compute.job`)**: Click **Run Rust FFI** or **Benchmark: Rust vs Python** to compare results, timings (ms), and speedup factor.

Build, install, and run its unit tests:

```bash
./scripts/start.sh
docker compose exec odoo odoo -d odoo_dev -i rust_compute_demo --without-demo=all --test-enable --test-tags /rust_compute_demo --http-port=8070 --stop-after-init
```
