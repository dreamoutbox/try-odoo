# Chapter: Kafka-Like Producer & Consumer in Odoo

This addon (`event_stream_demo`) teaches how Odoo implements **event-driven, Kafka-style Producer/Consumer** workflows using PostgreSQL as an append-only topic log, independent **Consumer Groups** with committed **Offsets**, **Consumer Lag**, **Replay**, and **Dead Letter Queue (DLQ) Redrive**.

---

## 1. How Does Odoo Usually Handle Kafka-Like Messaging?

Odoo does **not** ship with a built-in message broker like Apache Kafka or RabbitMQ. In real-world Odoo architectures, teams solve producer/consumer decoupling in two tiers depending on scale:

### Tier 1: Pure Odoo — Transactional Outbox + Consumer Offset Log (This App)
For internal decoupling across modules or moderate event volumes (up to tens of thousands of events per hour), PostgreSQL itself acts as the append-only log:

1. **Producer** appends an immutable row to an Outbox / Topic table (`event.stream.message`) inside the **same database transaction** as the business action (e.g., confirming an order).
2. **`ir.cron._trigger()`** fires a post-commit PostgreSQL `NOTIFY cron_trigger`, waking the background cron worker immediately after the transaction commits.
3. **Consumer Groups** (`event.consumer.group`) each keep their own `last_offset` cursor and pull messages where `offset > last_offset` in strict order (`ORDER BY offset ASC`).
4. **Live feedback**: When background consumers finish a batch, `published_by_id._bus_send("simple_notification", ...)` notifies the user in the browser.

### Tier 2: Production Bridge to Real Kafka / RabbitMQ / Redis Streams
When external microservices (Go, Rust, Java, Node.js) need to subscribe at high throughput:

- **Odoo as Producer**: Never call `kafka_producer.send(...)` directly inside `create()`/`write()`! Odoo rolls back and retries transactions on serialization conflicts or validation errors — publishing mid-transaction leaks **phantom events**. Instead:
  - Write to an Odoo Outbox table (`event.stream.message`) in the same DB transaction, then have a background relay (`ir.cron` or **Debezium CDC** reading PostgreSQL WAL) push rows to Kafka.
  - Or enqueue the publish in `self.env.cr.postcommit.add(...)` for best-effort fire-and-forget.
- **Odoo as Consumer**: Run a lightweight external Python worker (`confluent-kafka` / `pika`) that consumes from Kafka and calls Odoo via the **JSON-RPC API** (`POST /jsonrpc` with `object.execute_kw`), or uses Odoo's ORM directly in a dedicated worker process.

---

## 2. Example Scenario: E-Commerce Order Events

Imagine an e-commerce order lifecycle where the Order service should **not** hard-code calls to Billing, Inventory, or Analytics:

```text
  [Producer: Order Action]
            |
            v  (same DB transaction — Transactional Outbox)
  +------------------------------------------------------+
  | Topic: "orders" (append-only, immutable)             |
  |  offset 1: order.placed    (CUST-001, ORD-0001)      |
  |  offset 2: order.cancelled (CUST-002, ORD-0002)      |
  |  offset 3: order.placed    (CUST-ERR, ORD-0003)      |
  +------------------------------------------------------+
       |                      |                      |
       v                      v                      v
[billing-service]     [inventory-service]    [analytics-service]
 last_offset = 3       last_offset = 3        last_offset = 3
 - handles placed,     - handles placed,      - tracks ALL
   refunded              cancelled              event types
 - skips cancelled     - skips refunded
```

### Why This Differs from a Background Job Queue (`async_task_demo`)

| Aspect | Job Queue (`async_task_demo`) | Event Stream (`event_stream_demo`) |
| --- | --- | --- |
| Delivery model | Point-to-point (1 task -> 1 worker) | Pub/Sub fan-out (1 event -> N consumer groups) |
| After processing | Task is marked `done` | Event stays in topic log forever (append-only) |
| Adding a new consumer | Cannot see past tasks | New group starts at `last_offset = 0` and replays history |
| Consumer failure | Task retries or fails globally | Only that group logs a DLQ entry; other groups keep going |

---

## 3. Architecture of `event_stream_demo`

- `models/event_stream_message.py` (`event.stream.message`):
  - Append-only topic log.
  - Uses `pg_advisory_xact_lock(hashtext(...))` during `create()` to assign strictly monotonic `offset` values per topic under concurrent producers.
  - Calls `cron.sudo()._trigger()` to wake consumers asynchronously right after commit.
- `models/event_consumer_group.py` (`event.consumer.group`):
  - Tracks `last_offset`, computes `latest_topic_offset` and `lag = max(0, latest - last_offset)`.
  - Supports **Pause / Resume**, **Replay from Offset 0**, and isolated error handling per group.
  - `_cron_consume_all_groups()` drains active groups and commits progress via `ir.cron._notify_progress()` + `cr.commit()`.
- `models/event_consumer_delivery.py` (`event.consumer.delivery`):
  - Audit trail and **Dead Letter Queue (DLQ)** for every `(group, message)` execution.
  - Includes **Redrive (DLQ)** to re-run failed deliveries once the root cause is fixed.

---

## 4. Hands-On Walkthrough in Odoo UI

Open **Event Stream** from the main app switcher:

### Experiment 1: Fan-Out Publishing
1. Open **Topic Stream (Producer)** and click **Publish order.placed**.
2. Notice the HTTP request returns immediately (non-blocking).
3. Within a moment, a toast notification confirms all 3 consumer groups processed the event.
4. Click the message row to inspect **Consumer Deliveries**: `billing-service`, `inventory-service`, and `analytics-service` each independently processed offset 1.

### Experiment 2: Pause a Consumer & Watch Consumer Lag
1. Open **Consumer Groups** and click **Pause** on `analytics-service`.
2. Return to **Topic Stream (Producer)** and publish 2 more events (`order.placed`, `order.cancelled`).
3. Return to **Consumer Groups**:
   - `billing-service` and `inventory-service` have `lag = 0`.
   - `analytics-service` shows `lag = 2`!
4. Click **Resume** on `analytics-service` and refresh — it catches up in strict offset order until `lag = 0`.

### Experiment 3: Replay from Offset 0
1. On **Consumer Groups**, click **Replay from 0** on `analytics-service`.
2. Its `last_offset` resets to `0`, the background worker wakes up, and it re-reads every historical event in the `orders` topic without affecting `billing-service` or `inventory-service`.

### Experiment 4: Failure Isolation & DLQ Redrive
1. On **Topic Stream (Producer)**, click **Publish Poison Event (Billing Fail)**.
2. Open **Delivery & DLQ Log** and filter by **Failed (DLQ)**:
   - `billing-service` recorded a `Failed (DLQ)` delivery.
   - Meanwhile, `inventory-service` and `analytics-service` **succeeded** on the exact same offset — proving consumer isolation.
3. Click **Redrive (DLQ)** on the failed delivery to fix the simulated fault and re-process it cleanly.
