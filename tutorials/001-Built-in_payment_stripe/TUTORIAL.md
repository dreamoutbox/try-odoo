# Built-in `payment_stripe` in Odoo 18

Odoo 18 ships with a built-in `payment_stripe` module. It only depends on `payment`, so you can test real Stripe payments without installing Accounting (`account`) or eCommerce (`website_sale`).

## How Built-in `payment_stripe` Works

- **Provider (`payment.provider`)**: Stores your Stripe keys, test/live flag, enabled payment methods, and webhook secret in the database (`payment_provider` table).
- **Checkout Flow**: Uses **Stripe.js v3 Web Elements** with a deferred `PaymentIntent` flow on `/payment/pay`. Card details go directly from the browser to Stripe; Odoo never touches raw card numbers.
- **Transaction (`payment.transaction`)**: Created when the user clicks Pay, tracks status (`draft` -> `pending` -> `done` / `error`), stores the Stripe `pi_...` provider reference, and supports full/partial refunds from the backend.
- **Confirmation Routes**:
  - `GET /payment/stripe/return` — browser returns here after payment; Odoo fetches the `PaymentIntent` from the Stripe API and marks the transaction `done`.
  - `POST /payment/stripe/webhook` — receives async Stripe events (`payment_intent.succeeded`, etc.), verified with HMAC signature (`stripe_webhook_secret`).

## Step-by-Step Setup in Local Odoo 18 (`odoo_dev`)

### 1. Install `payment_stripe`

```bash
docker compose exec -T odoo odoo -d odoo_dev -i payment_stripe --http-port=8070 --stop-after-init
docker compose restart odoo
```

### 2. Open the Stripe Provider Form

Without `account` or `website_sale` installed, `payment` does not add a top-level menu item. Open the window action directly:

- **Payment Providers**: `http://localhost:8069/odoo/action-payment.action_payment_provider`
- Click **Stripe** to open its form.

### 3. Configure Test Mode & Keys (Odoo 18 UI)

In Odoo 18, `payment.provider` uses **State** (`state`) and **Published** (`is_published`):

- Set **State** to **Test Mode** (`state = 'test'`).
- Turn **Published** (`is_published`) **on** so Stripe appears on the payment form.
- Paste your `.env` values into:
  - **Publishable Key** (`pk_test_...`)
  - **Secret Key** (`sk_test_...`)
- **Webhook Signing Secret**:
  - Do **not** click **Generate your webhook** on `localhost:8069` (Stripe cannot reach localhost).
  - For basic card testing, leave it empty because `/payment/stripe/return` fetches the `PaymentIntent` status directly from Stripe.
  - To test real webhooks locally, run Stripe CLI:
    ```bash
    stripe listen --forward-to http://localhost:8069/payment/stripe/webhook
    ```
    Then paste the printed `whsec_...` signing secret into **Webhook Signing Secret** and save.
- Under the **Configuration** tab, ensure at least **Card** is enabled in Payment Methods.

### 4. Make a Test Payment

Open Odoo's built-in standalone payment page:

- `http://localhost:8069/payment/pay?amount=25&reference=DEMO-001`

Enter Stripe's test card:

- **Card**: `4242 4242 4242 4242` (or `4111 1111 1111 1111`)
- **Expiry**: any future date (e.g. `12/30`)
- **CVC**: any 3 digits (e.g. `123`)

### 5. Inspect the Transaction & Test Refund

Open the transactions list:

- **Payment Transactions**: `http://localhost:8069/odoo/action-payment.action_payment_transaction`

You will see `DEMO-001` in state **Confirmed** (`done`) with the Stripe `pi_...` Provider Reference, plus a **Refund** button on the form.

## Note on `.env`

Built-in `payment_stripe` reads credentials from the `payment_provider` database record rather than environment variables. If you want environment-driven secrets or a custom domain checkout flow, build a standalone custom addon that reads `STRIPE_SECRET_KEY` and `STRIPE_PUBLISHABLE_KEY` via `os.environ` (with `env_file: .env` in `docker-compose.yml`).
