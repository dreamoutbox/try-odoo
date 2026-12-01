#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

cd "${PROJECT_ROOT}"

DB_NAME="${1:-odoo_dev}"

if ! docker compose ps --status running --services | grep -qx "odoo"; then
    echo "Error: Odoo service is not running. Start it first with ./scripts/start.sh" >&2
    exit 1
fi

echo "Installing payment_stripe into database '${DB_NAME}'..."
docker compose exec -T odoo odoo -d "${DB_NAME}" -i payment_stripe --http-port=8070 --stop-after-init

echo "Restarting Odoo service..."
docker compose restart odoo

echo "payment_stripe installed."
echo "Configure Stripe provider: http://localhost:8069/odoo/action-payment.action_payment_provider"
echo "Test payment page: http://localhost:8069/payment/pay?amount=25&reference=DEMO-001"
