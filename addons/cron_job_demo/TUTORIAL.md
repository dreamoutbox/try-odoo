# Tutorial: Scheduled Actions (`ir.cron`) in Odoo 20

In Linux, you schedule recurring background jobs in `crontab`. In Odoo, the equivalent is **Scheduled Actions** stored in the `ir.cron` database model and executed automatically by Odoo's built-in cron worker thread.

This addon (`addons/cron_job_demo`) demonstrates two real-world cron patterns:
1. **Heartbeat job** (every 1 minute, like `* * * * *`): records a timestamped heartbeat row in `cron.job.log`.
2. **Cleanup / retention job** (every 1 hour, like `0 * * * *`): deletes old heartbeat logs beyond the latest 50 rows.

---

## Linux `crontab` vs Odoo `ir.cron`

| Concept | Linux `crontab` | Odoo 20 `ir.cron` |
|---|---|---|
| Where jobs live | `/etc/crontab` or `crontab -e` | `ir.cron` table in PostgreSQL (XML `data/` + editable in UI) |
| Schedule syntax | `* * * * *` (minute/hour/day/month/dow) | `interval_number` + `interval_type` (`minutes`, `hours`, `days`, `weeks`, `months`) + `nextcall` |
| Command executed | Shell command / script | Python snippet in `code`, e.g. `model._cron_record_heartbeat()` |
| Execution context | OS user shell (no DB transaction) | Odoo `env` with ORM, PostgreSQL transaction, auto-rollback on error |
| Overlap protection | Needs manual `flock` | Built-in row lock (`SELECT ... FOR UPDATE SKIP LOCKED`) |
| Run manually now | Run command in terminal | Click **Run Manually** in UI or call `cron.method_direct_trigger()` |
| Failure tracking | Check mail/syslog | Automatic `failure_count` and `first_failure_date` fields |

---

## Architecture Overview

```text
addons/cron_job_demo/
├── __init__.py
├── __manifest__.py                 # Loads security, ir.cron data, views, and menus
├── data/
│   └── ir_cron_data.xml            # Defines the 2 scheduled actions (noupdate="1")
├── models/
│   ├── __init__.py
│   ├── cron_job_type.py            # Enum: heartbeat, cleanup
│   ├── cron_trigger_source.py      # Enum: scheduled, manual
│   ├── cron_job_status.py          # Enum: success, failed
│   └── cron_job_log.py             # Execution log model + _cron_* methods + UI buttons
├── security/
│   └── ir.access.csv               # Odoo 20 ir.access rules for cron.job.log
├── views/
│   ├── cron_job_log_views.xml      # List, form, search views + header trigger buttons
│   └── cron_job_menus.xml          # "Cron Jobs" app -> Execution Logs + Scheduled Actions
├── tests/
│   ├── __init__.py
│   └── test_cron_job_log.py        # Unit tests for cron logic, ir.cron XML, and menu visibility
└── TUTORIAL.md                     # This guide
```

---

## Step 1: Write the Cron Method on Your Model

By convention, methods called by `ir.cron` are prefixed with `_cron_` and decorated with `@api.model`:

```python
@api.model
def _cron_record_heartbeat(self, trigger_source=CronTriggerSource.SCHEDULED.value):
    lastcall = self.env.context.get("lastcall")
    ...
    return self.create({...})
```

Key details:
- Because `_cron_*` starts with `_`, it is **private** — it cannot be called directly from external `/json/2` RPC requests, only from inside Odoo (including `ir.cron`).
- Odoo automatically passes `lastcall` (previous successful run timestamp) in `self.env.context.get("lastcall")`.
- Each cron execution runs in its own database transaction: if an unhandled exception is raised, Odoo rolls back the transaction and increments `failure_count`.

---

## Step 2: Register the Schedule in `data/ir_cron_data.xml`

```xml
<odoo noupdate="1">
    <record id="ir_cron_demo_heartbeat" model="ir.cron">
        <field name="name">Cron Demo: Record Heartbeat</field>
        <field name="model_id" ref="model_cron_job_log"/>
        <field name="state">code</field>
        <field name="code">model._cron_record_heartbeat()</field>
        <field name="interval_number">1</field>
        <field name="interval_type">minutes</field>
        <field name="priority">5</field>
        <field name="active" eval="True"/>
    </record>
</odoo>
```

Important notes for Odoo 20:
- Always wrap `ir.cron` records in `<odoo noupdate="1">` so that when an admin pauses a job or changes its interval in the UI, upgrading the module (`-u cron_job_demo`) does **not** overwrite their settings.
- `model_id` uses `ref="model_cron_job_log"` (Odoo auto-generates XML ID `model_<name_with_underscores>` for every model).
- `state` must be `code`, and `code` calls `model.<method>()` where `model` is bound to `env[model_id.model]`.
- `priority` ranges from `0` (highest) to `10` (lowest).
- Older Odoo tutorials mention `numbercall` and `doall` — both were **removed** in Odoo 18+; do not include them in Odoo 20.

---

## Step 3: Triggering a Cron Out-of-Band (Bonus Pattern)

Besides waiting for `nextcall`, Odoo provides two ways to trigger a cron programmatically:
- **Synchronous immediate run** (useful in tests or admin buttons):
  ```python
  self.env.ref("cron_job_demo.ir_cron_demo_heartbeat").method_direct_trigger()
  ```
- **Asynchronous background run** (enqueues a run on the cron worker without blocking the HTTP request):
  ```python
  self.env.ref("cron_job_demo.ir_cron_demo_heartbeat")._trigger()
  ```

---

## Step 4: Install, Test, and Watch It Run Live

1. Install the module and run its unit tests:

```bash
docker compose exec -T odoo odoo -d odoo_dev -i cron_job_demo \
  --test-enable --test-tags /cron_job_demo --http-port=8070 --stop-after-init
```

2. Open `http://localhost:8069`, refresh the browser, and open the **Cron Jobs** app from the app switcher:
   - **Execution Logs**: Watch new `Heartbeat Check` rows appear every minute with trigger `Scheduled (ir.cron)`, or click **Run Heartbeat Now** / **Run Cleanup Now** to test immediately.
   - **Scheduled Actions** (admin only): View and edit the `Cron Demo:` `ir.cron` records directly (change interval, pause by unchecking Active, inspect `nextcall` / `lastcall`, or click **Run Manually**).
   - You can also manage all system cron jobs in **Settings -> Technical -> Automation -> Scheduled Actions** (requires Developer Mode).
