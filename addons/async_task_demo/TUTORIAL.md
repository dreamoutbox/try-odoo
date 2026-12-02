# Chapter: Background Tasks — Request & Non-Blocking Execution

This chapter builds [`addons/async_task_demo`](./__manifest__.py) to answer:

1. **Why do long external API calls freeze Odoo's UI?**
2. **How does Odoo natively run long work in the background without Celery/Redis?**
3. **How do we push `"Hey, this task is finished!"` to the user's browser when the worker finishes?**
4. **Is `httpbin.org/delay/N` a good way to simulate slow work, or are there better options?**

---

## 1. The Problem: Blocking HTTP Workers

When a user clicks a button on an Odoo form or list:

1. The browser sends an RPC `POST /web/dataset/call_button` to an Odoo HTTP worker.
2. That HTTP worker opens one PostgreSQL transaction (`self.env.cr`) and waits until your Python method returns.
3. If your Python method calls `requests.get("https://httpbin.org/delay/5")` directly:
   - The user stares at Odoo's loading spinner (`"Loading..."`) for 5+ seconds.
   - Real APIs that take > 60 seconds hit Nginx / `--limit-time-real` worker timeouts and fail with **504 Gateway Timeout** or abort the transaction.
   - Fewer HTTP workers remain free for other users.

### Why NOT spawn `threading.Thread` inside the button click?

A common temptation is:

```python
# ANTI-PATTERN in Odoo HTTP handlers:
threading.Thread(target=self._do_work).start()
```

Do **not** do this in Odoo:

- `self.env` and `self.env.cr` belong to the HTTP request and are **closed** as soon as the controller returns. Using them inside a detached thread causes `Cursor already closed` errors or leaks connections.
- If the container restarts mid-request, an in-memory Python thread disappears silently with no DB audit trail or retry.
- Raw threads bypass Odoo's `ir.cron` worker pool and `--limit-time-real-cron` safety controls.

---

## 2. Odoo's Built-In Pattern: Queue Table + `ir.cron._trigger()` + `bus.bus`

Odoo solves this natively (used by core modules such as `base_geolocalize`, EDI, and IAP) in four steps:

```
User clicks "Run in Background"
  │
  ├─► [HTTP Worker — < 50ms, non-blocking]
  │     1. Save job row in async.task (state="queued", requested_by_id=env.user)
  │     2. Call cron._trigger()
  │     3. Return display_notification ("Queued!") immediately
  │     └─ On HTTP commit: Odoo emits PostgreSQL `NOTIFY cron_trigger`
  │
  └─► [Background Cron Worker — wakes up immediately via LISTEN cron_trigger]
        4. Claims queued row -> sets state="running" -> _notify_progress() + cr.commit()
        5. Runs slow external call (e.g. GET https://httpbin.org/delay/5)
        6. Writes state="done" (or "failed") + duration + response preview
        7. Calls task.requested_by_id._bus_send("simple_notification", ...)
        8. _notify_progress() + cr.commit() commits task AND flushes WebSocket bus message
             └─ User's browser receives toast anywhere in Odoo!
```

### Key Code Walkthrough

1. **Non-blocking enqueue** ([`action_queue_background`](models/async_task.py#L156-L185)):
   - Records `requested_by_id = self.env.user.id` and `state = "queued"`.
   - Calls `self.env.ref("async_task_demo.ir_cron_process_async_tasks")._trigger()`.
   - `_trigger()` creates a row in `ir.cron.trigger` and registers a post-commit hook (`NOTIFY cron_trigger`). Because Odoo's cron threads block on `select()` listening to PostgreSQL `cron_trigger`, the worker wakes up almost instantly instead of waiting for the 1-minute interval.
   - Returns `"tag": "display_notification"` with `"next": {"type": "ir.actions.client", "tag": "soft_reload"}` so the user gets instant feedback and the table updates immediately without stalling.

2. **Isolated per-task commits in the worker** ([`_cron_process_queued_tasks`](models/async_task.py#L341-L386)):
   - Commits `state = "running"` *before* calling `requests.get(...)` using `ir.cron._notify_progress(...)` + `cr.commit()`, so anyone checking the UI sees `"Running"` live.
   - Wraps the target call in `try/except` inside [`_execute_single_task`](models/async_task.py#L403-L440) so one network timeout never crashes the batch.

3. **Critical Gotcha — Notify `requested_by_id`, NOT `self.env.user`!**
   - Background cron jobs execute as **`OdooBot`** (`SUPERUSER_ID`).
   - Calling `self.env.user._bus_send(...)` inside a cron would send the toast to `OdooBot`, and the human user in Chrome would never see it.
   - Saving `requested_by_id` when queuing and calling [`self.requested_by_id._bus_send("simple_notification", payload)`](models/async_task.py#L530-L574) delivers a live WebSocket popup right to the user who clicked the button — even if they navigated away to another app while waiting.

4. **Zero custom JS required for the toast**:
   - Declaring `"depends": ["base", "bus"]` in [`__manifest__.py`](__manifest__.py) loads Odoo's built-in `SimpleNotificationPlugin` (`bus/static/src/simple_notification_plugin.js`), which listens for `"simple_notification"` events over `/websocket` (or `/websocket/peek_notifications` fallback) and displays the toast automatically.

---

## 3. Handling Failures & Automatic Retries

External HTTP APIs fail transiently (timeouts, `502`, `503`). You do not want to lose a job on the first hiccup, nor retry an unrecoverable endpoint forever.

### How the Retry State Machine Works ([`_handle_attempt_failure`](models/async_task.py#L442-L491))

```
queued ──► running ──► (HTTP 200) ────────────────────────────────► done (green sticky toast)
              │
              └─► (exception / HTTP 503)
                    ├─ attempt < 1 + max_retries ──► retry_wait  (warning toast)
                    │     (sets next_retry_at = now + base * 2^(attempt-1))
                    │     (schedules cron._trigger(at=next_retry_at))
                    │
                    └─ retries exhausted ──────────► failed      (red sticky toast)
```

- **Exponential backoff**: With `max_retries = 2` and `retry_delay_seconds = 15`:
  - Attempt 1 fails -> waits **15s** (`15 * 2^0`) before retry #1 (`state = "retry_wait"`).
  - Attempt 2 fails -> waits **30s** (`15 * 2^1`) before retry #2.
  - Attempt 3 fails -> marks **`failed`** permanently (`FAILED PERMANENTLY` in `attempt_log`) so it stops consuming worker slots.
- **Why `_ready_tasks_domain` checks `next_retry_at <= now`**:
  - Calling `cron._trigger(at=next_retry_at)` schedules a deferred trigger row. Remember that Odoo's cron wakeup interval has **~1-minute granularity** (and other tasks clicking `_trigger()` can wake the worker earlier!).
  - Filtering `retry_wait` rows by `("next_retry_at", "<=", now)` guarantees a waiting job is never executed prematurely if another job wakes the worker early.
- **Manual override (`action_retry_now`)**:
  - From **`Waiting Retry`** or **`Failed`**, click **`Retry Now`** ([`action_retry_now`](models/async_task.py#L187-L203)) to re-queue immediately without wiping `attempt_count` or `attempt_log`.

### Two Built-In Failure Demos

1. **`Flaky API (Retries -> Success)`**:
   - Attempts 1 and 2 hit `https://httpbin.org/status/503` (simulating transient upstream outages).
   - Attempt 3 switches to `https://httpbin.org/delay/2` and succeeds (`200 OK`), proving automatic recovery end-to-end.
2. **`HTTPBin 503 Error (always fails)`**:
   - Hits `https://httpbin.org/status/503` on every attempt until `max_retries` is exhausted, transitioning cleanly to **`Failed`** with a sticky red toast and full **Attempt History** log.

---

## 4. Is `httpbin.org/delay/<N>` a Good Example?

**Yes — with one small improvement.**

### Why `https://httpbin.org/delay/5` is a great teaching target

- It performs a real TCP/TLS/HTTP round-trip where the remote server intentionally holds the HTTP response open for `N` seconds.
- It proves Odoo's HTTP worker is free during real network I/O blocking — unlike `time.sleep`, you also inspect the real HTTP status code and JSON response returned from the remote API.

### Tradeoffs & What `async_task_demo` Adds

| Option | Pros | Caveats | When to Use |
| :--- | :--- | :--- | :--- |
| **`https://httpbin.org/delay/{N}`** (default) | Real network I/O wait + real JSON response | Capped at **10 seconds** by httpbin; requires internet; public host can rate-limit (`429`/`503`) | Interactive demos & realistic API latency |
| **Local Simulated Wait (`time.sleep`)** | Works offline; 100% deterministic; supports `11..60s` tests | Doesn't exercise sockets/TLS/HTTP timeouts | Offline dev, >10s jobs, rate-limit fallback |
| **Unit-test mock (`unittest.mock.patch`)** | Runs in milliseconds; zero external flakiness | Only for automated CI/unit tests | `tests/test_async_task.py` |

### Production Alternatives Beyond Built-In `ir.cron`

- **Built-in `ir.cron._trigger()` + Queue Model** (this app): Best default for 90% of Odoo integrations (webhooks, PDF/report syncs, external API calls, batch imports) with **zero extra infrastructure**.
- **OCA `queue_job`**: Choose this when you need thousands of concurrent background jobs per minute, dedicated worker channels, rate limiting per external API, or automatic exponential backoff retries (`record.with_delay().my_method()`).

---

## 5. Try It Yourself in Odoo

1. Open **Background Tasks** (`http://localhost:8069`).
2. **Success flow**: Click **`Queue 5s HTTPBin`**:
   - Notice the `"Queued in Background"` toast appears **immediately** — there is zero loading spinner freeze.
   - Navigate away to **To-Do** or another app while it runs!
   - About 5 seconds later, a green sticky toast pops up: **`Task Finished: HTTPBin 5s Delay — Completed on attempt 1/3 in ~5.xxs (HTTP 200).`**
3. **Transient failure + automatic retry**: Click **`Queue Flaky (Retries -> Success)`**:
   - Attempt 1 fails with `HTTP 503` -> status becomes **`Waiting Retry`**, `next_retry_at` is scheduled `+15s`, and a yellow warning toast appears.
   - Attempt 2 fails with `HTTP 503` -> backoff doubles to `+30s`.
   - Attempt 3 hits `/delay/2` and completes with `HTTP 200` + green sticky toast! Open the record's **Attempt History** tab to inspect all 3 attempts (or click **`Retry Now`** on the form to skip waiting while testing).
4. **Exhausted failure**: Click **`Queue 503 (Fails)`**:
   - Fails 3 attempts (`1` initial + `2` retries) against `/status/503`, then stops in **`Failed`** with a sticky red toast.
5. **Side-by-side comparison (`Blocking` vs `Non-Blocking`)**:
   - Click **`+ New`** to create a custom task (e.g., `wait_seconds = 5`).
   - Click **`Run Blocking (Compare)`** -> feel how the browser freezes on `"Loading..."` for 5 seconds.
   - Click **`Reset to Draft`**, then click **`Run in Background`** -> returns in < 50ms and notifies you asynchronously via `bus.bus` when finished!

### Verify with Tests

```bash
docker compose exec -T odoo odoo -d odoo_dev -u async_task_demo --test-enable --test-tags /async_task_demo --http-port=8070 --stop-after-init
```
