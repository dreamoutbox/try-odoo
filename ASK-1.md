# Odoo 18 Development Q&A

## 1. Does Odoo have auto-reload, or do I need to restart the Odoo service?

Yes, Odoo has built-in auto-reload, and it is already enabled in `docker-compose.yml` via `command: ["--dev=reload,xml"]`.

What happens for each type of change:

| Change | Auto-reloaded? | What you need to do |
| --- | --- | --- |
| Python method logic (e.g., editing `action_start` in `addons/todo_app/models/todo_task.py`) | Yes (`--dev=reload`) | Save the file. Odoo's `watchdog` watcher automatically reloads Python. |
| Existing XML views (e.g., editing `<list>` or `<form>` in `addons/todo_app/views/todo_task_views.xml`) | Yes (`--dev=xml`) | Save the file and refresh the browser. Odoo reads view XML directly from disk instead of the database. |
| Model fields (add/rename/remove), `security/ir.model.access.csv`, new XML files in `__manifest__.py`, or new menus/actions | No (requires DB migration/data load) | Upgrade the module: `docker compose exec odoo odoo -d odoo_dev -u todo_app --no-http --stop-after-init`, then refresh the browser. |
| `config/odoo.conf` or `docker-compose.yml` | No | Restart the stack with `./scripts/stop.sh && ./scripts/start.sh`. |

## 2. Are `_menus` and `_task_views` required suffixes, or just naming conventions?

They are **just naming conventions** (recommended by Odoo's module guidelines: `<model>_views.xml` and `<app>_menus.xml`).

- **XML files**: Odoo does not auto-discover XML files by filename. It only loads the files explicitly listed in `"data"` in `addons/todo_app/__manifest__.py`, in the exact order listed. You could rename `todo_task_views.xml` to `anything.xml` and it would work as long as `__manifest__.py` points to `views/anything.xml`.
- **CSV files (important exception)**: CSV filenames *are* significant. Odoo derives the target model name from the filename, so `security/ir.model.access.csv` must match the `ir.model.access` model name.

## 3. Does `<button>` invoke Python methods by the `name` attribute?

Yes, when `type="object"` is set.

For example, in `addons/todo_app/views/todo_task_views.xml`:

```xml
<button name="action_start" string="Start" type="object" class="btn-primary"/>
```

When clicked, Odoo calls `action_start()` on the active `todo.task` recordset in `addons/todo_app/models/todo_task.py`.

The `type` attribute determines how `name` is interpreted:

- `type="object"`: `name` is a public Python method name on the view's model. Methods starting with `_` (private) cannot be invoked by buttons.
- `type="action"`: `name` is the XML ID of an Odoo action (for example `%(action_todo_task)d`), which opens a window, wizard, or report instead of calling a model method directly.
