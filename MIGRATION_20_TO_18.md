# Migration Notes: Odoo 20 to Odoo 18

This repository was migrated from **Odoo 20** to **Odoo 18** (`Odoo Server 18.0-20261124`) on PostgreSQL 18 (commit `5500156`).

## Summary of Changes

| Area | Odoo 20 | Odoo 18 |
|---|---|---|
| Base Docker image | `FROM odoo:20` | `FROM odoo:18` in `Dockerfile` |
| Database lifecycle | Existing `odoo_dev` volume | Cannot downgrade in-place; wiped via `./scripts/stop.sh --clean` and re-initialized |
| CLI demo flag | `--without-demo` | `--without-demo=all` |
| Addon manifest version | `"version": "20.0.1.0.0"` | `"version": "18.0.1.0.0"` |
| Model ACL CSV | `security/ir.access.csv` (`model_id`, `operation=crud`) | `security/ir.model.access.csv` (`model_id:id=model_<name>`, `perm_read,perm_write,perm_create,perm_unlink`) |
| `fields.Binary` / `fields.Image` | `BinaryValue` / `BinaryBytes` (`.size`, `.content`, `.filename`) | Base64-encoded ASCII `bytes` (or `False`) |
| `web_save()` + Binary pitfall | `BinaryValue.size` works directly | `web_save()` sets `bin_size=True`, returning `b"1.23 Kb"`; read with `with_context(bin_size=False)` before `base64.b64decode()` |
| `ir.cron` progress API | `ir.cron._commit_progress(processed, remaining=...)` | Cumulative `ir.cron._notify_progress(done=..., remaining=...)` + explicit `self.env.cr.commit()` (gated on `ir_cron_progress_id`) |
| `call_kw` import | `from odoo.service.model import call_kw` | `from odoo.api import call_kw` |
| External RPC API | `POST /json/2/<model>/<method>` with `Authorization: Bearer <key>` | `POST /jsonrpc` (`common.authenticate` + `object.execute_kw`) |
| External `fields.Image` payload | `{"filename": "...", "content": "<b64>"}` | Plain base64 string `"<b64>"` |
| Built-in `payment_stripe` | `is_live` boolean + `is_published` | `state` Selection (`test`, `enabled`, `disabled`) + `is_published` |
| User Home Action | `action_id` removed from Users form view | `action_id` (**Home Action**) available in Users -> **Preferences** |
| OCA `web_responsive` | Branch `20.0` | Branch `18.0` |

## Details & Pitfalls

1. **Database Downgrade Is Not Supported**:
   Odoo 20 database schemas cannot be downgraded to Odoo 18. After changing `Dockerfile` to `FROM odoo:18`, wipe old volumes with `./scripts/stop.sh --clean`, rebuild with `./scripts/start.sh`, and re-initialize `odoo_dev`.

2. **ACL CSV Format (`security/ir.model.access.csv`)**:
   Odoo 20's `ir.access.csv` (`id,name,model_id,group_id/id,operation,domain`) does not exist in Odoo 18. Use `ir.model.access.csv`:
   ```csv
   id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink
   access_todo_task_user,todo.task user,model_todo_task,base.group_user,1,1,1,1
   ```

3. **`fields.Binary` and `bin_size=True` in `web_save()`**:
   In Odoo 18, `fields.Binary` stores raw bytes in the filestore (`/var/lib/odoo/filestore/<db>/`) when `attachment=True`, and transfers base64-encoded `bytes` at the ORM/RPC boundary. Because `web_save()` calls `web_read()` with `bin_size=True`, reading `record.file_data` returns a size label (`b"1.23 Kb"`) instead of base64 data. Always read `self.with_context(bin_size=False).file_data` before calling `base64.b64decode()`. See `addons/file_upload_demo/ASK.md` for details.

4. **External Client (`call_odoo_from_external/`)**:
   Odoo 18 does not expose `/json/2/<model>/<method>`. `call_odoo_from_external/odoo_client.py` now authenticates once via `common.authenticate` (still accepting an RPC API key from `res.users.apikeys`) and invokes ORM methods via `object.execute_kw` on `POST /jsonrpc`.

## What Stayed the Same

- **Views**: `<list>` (instead of `<tree>`), `invisible="..."` expressions, and `display="always"` on `<list><header>` buttons all work identically in Odoo 18.
- **Async & Bus APIs**: `ir.cron._trigger()`, `BusListenerMixin._bus_send("simple_notification", ...)`, and `res.users.apikeys._generate()` work the same way in Odoo 18.
- **Runtime Environment**: Both `odoo:20` and `odoo:18` run on Ubuntu 24.04 Noble (Python 3.12, GLIBC 2.39), so `requirements.txt`, the Rust FFI `cdylib` (`libodoo_rust_compute.so`), and `postgres:18` work without changes.
