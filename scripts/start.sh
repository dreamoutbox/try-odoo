#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

cd "${PROJECT_ROOT}"

echo "Starting Odoo 18 and PostgreSQL 18..."
docker compose up -d --build

echo "Odoo 18 is starting at http://localhost:8069"
echo "Adminer is starting at http://localhost:8080 (Server: db, User: odoo, DB: odoo_dev)"
echo "Run 'docker compose logs -f odoo' to follow server logs."
