# Tutorial: Using an External Python Package (`qrcode`) in an Odoo 20 Addon

This guide walks through how `addons/qr_code_demo` integrates the third-party `qrcode` Python package into a standalone Odoo 20 app running in Docker Compose.

## Architecture Overview

```text
requirements.txt                  # Pins external Python packages (qrcode==8.2)
Dockerfile                        # Extends odoo:20 and installs requirements.txt
docker-compose.yml                # Builds the custom image (build: .)
addons/qr_code_demo/
├── __init__.py
├── __manifest__.py               # Declares external_dependencies: {"python": ["qrcode"]}
├── models/
│   ├── __init__.py
│   ├── qr_error_correction.py    # Enum mapping Odoo Selection values to qrcode constants
│   └── qr_code_item.py           # Generates PNG bytes via qrcode -> fields.Image
├── security/
│   └── ir.access.csv             # Grants internal users access (required for UI visibility)
├── views/
│   ├── qr_code_item_views.xml    # List, form, search views rendering widget="image"
│   └── qr_code_menus.xml         # Standalone "QR Codes" app menu
└── tests/
    ├── __init__.py
    └── test_qr_code_item.py      # Verifies PNG output, validation, and menu visibility
```

## Step 1: Install the Python Package in Docker

The official `odoo:20` image does not include `qrcode`. Install it by extending the base image instead of running `pip` manually inside a container (which would be lost on container recreate).

1. Pin the package in `requirements.txt`:

```text
qrcode==8.2
```

2. Create `Dockerfile` extending `odoo:20`:

```dockerfile
FROM odoo:20

USER root
COPY requirements.txt /tmp/requirements.txt
RUN pip3 install --no-cache-dir --break-system-packages -r /tmp/requirements.txt \
    && rm -f /tmp/requirements.txt

USER odoo
```

- `USER root` is needed because the default `odoo` user cannot write to system Python site-packages.
- `--break-system-packages` is required on PEP 668 Debian/Ubuntu Python environments inside `odoo:20`.
- `USER odoo` restores the non-root runtime user before the container starts.

3. Point `docker-compose.yml` to `build: .` (replacing `image: odoo:20`), and start with `--build`:

```bash
./scripts/start.sh
```

## Step 2: Declare `external_dependencies` in `__manifest__.py`

In `addons/qr_code_demo/__manifest__.py`, declare the Python import name under `external_dependencies`:

```python
{
    "name": "QR Code Generator",
    "version": "20.0.1.0.0",
    "depends": ["base"],
    "external_dependencies": {
        "python": ["qrcode"],
    },
    "data": [
        "security/ir.access.csv",
        "views/qr_code_item_views.xml",
        "views/qr_code_menus.xml",
    ],
    "installable": True,
    "application": True,
}
```

- Odoo checks `external_dependencies["python"]` before installing the addon and raises a clear error if the package is missing.
- `"application": True` makes the addon appear under the default **Apps** filter and in the top-left app switcher.

## Step 3: Wrap Library Constants in an Enum

`addons/qr_code_demo/models/qr_error_correction.py` defines `QrErrorCorrection(str, Enum)` so the model never passes raw strings or magic constants directly:

- `QrErrorCorrection.selection()` supplies Odoo's `fields.Selection` choices.
- `to_qrcode_constant()` translates `"L"`, `"M"`, `"Q"`, `"H"` into `qrcode.constants.ERROR_CORRECT_*`.

## Step 4: Call `qrcode` Inside the ORM Model

In `addons/qr_code_demo/models/qr_code_item.py`:

1. Store the rendered QR code in `fields.Image(compute="_compute_qr_image", store=True, readonly=True)`.
2. Trigger recomputation automatically with `@api.depends("content", "error_correction", "box_size")`.
3. Render the image into an in-memory `io.BytesIO()` buffer and wrap the raw PNG bytes in Odoo 20's `BinaryBytes`:

```python
buffer = io.BytesIO()
qr.make_image(fill_color="black", back_color="white").save(buffer, format="PNG")
record.qr_image = BinaryBytes(buffer.getvalue(), filename=f"qr-{record.id or 'preview'}.png")
```

Note: In Odoo 20, `fields.Binary` / `fields.Image` expects a `BinaryValue` (such as `BinaryBytes`), not raw `bytes`.

4. Add `@api.constrains("box_size")` to reject invalid sizes before saving.

## Step 5: Grant Model Access (`security/ir.access.csv`)

In Odoo 20, `ir.access.csv` grants permissions to internal users (`base.group_user`):

```csv
id,name,model_id,group_id/id,operation,domain
access_qr_code_item_user,qr.code.item user,qr.code.item,base.group_user,crud,
```

Without this file, Odoo hides the app's menus from non-superuser accounts and blocks access to `qr.code.item`.

## Step 6: Display the Generated Image in Views

In `addons/qr_code_demo/views/qr_code_item_views.xml`:

- List view thumbnail: `<field name="qr_image" widget="image" options="{'size': [48, 48]}"/>`
- Form view preview: `<field name="qr_image" widget="image" nolabel="1" options="{'size': [240, 240]}"/>`

`addons/qr_code_demo/views/qr_code_menus.xml` registers the top-level **QR Codes** menu linked to `action_qr_code_item`.

## Step 7: Install and Run Unit Tests

`addons/qr_code_demo/tests/test_qr_code_item.py` verifies three things:

1. Creating a `qr.code.item` generates valid PNG bytes (`item.qr_image.content.startswith(b"\x89PNG\r\n\x1a\n")`).
2. Out-of-range `box_size` raises `ValidationError`.
3. `menu_qr_code_root` is visible to `base.user_admin` via `ir.ui.menu._visible_menu_ids()`.

Build the image, install the addon, and run its tests:

```bash
./scripts/start.sh
docker compose exec odoo odoo -d odoo_dev -i qr_code_demo --without-demo --test-enable --test-tags /qr_code_demo --http-port=8070 --stop-after-init
```

For subsequent edits to `qr_code_demo`, upgrade and re-run tests with `-u`:

```bash
docker compose exec odoo odoo -d odoo_dev -u qr_code_demo --test-enable --test-tags /qr_code_demo --http-port=8070 --stop-after-init
```
