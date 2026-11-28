#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

cd "${PROJECT_ROOT}"

if [[ "${1:-}" == "--clean" ]]; then
  echo "Stopping Odoo 20 stack and removing volumes..."
  docker compose down -v
  exit 0
fi

echo "Stopping Odoo 20 stack..."
docker compose down
