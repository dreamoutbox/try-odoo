#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

export ODOO_URL="${ODOO_URL:-http://localhost:8069}"
export ODOO_DB="${ODOO_DB:-odoo_dev}"
export ODOO_USER="${ODOO_USER:-admin}"

if [[ -z "${ODOO_API_KEY:-}" ]]; then
    echo "ODOO_API_KEY is not set; generating a 1-day dev RPC API key from local Docker Odoo..."
    KEY_LINE="$(
        cd "${PROJECT_ROOT}" && \
        docker compose exec -T odoo odoo shell -d "${ODOO_DB}" --no-http --log-level=error \
            < "${SCRIPT_DIR}/generate_dev_api_key.py" \
            | grep "^GENERATED_ODOO_API_KEY=" \
            | tail -n 1
    )"
    if [[ -z "${KEY_LINE}" ]]; then
        echo "Failed to generate dev API key. Ensure Odoo is running (./scripts/start.sh) or export ODOO_API_KEY." >&2
        exit 1
    fi
    export ODOO_API_KEY="${KEY_LINE#GENERATED_ODOO_API_KEY=}"
fi

exec python3 "${SCRIPT_DIR}/main.py" "$@"
