#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

cd "${PROJECT_ROOT}"

DB_NAME="${1:-odoo_dev}"
OCA_BRANCH="${2:-18.0}"
OCA_REPO="https://github.com/OCA/web.git"
TARGET_DIR="${PROJECT_ROOT}/addons/web_responsive"

if ! command -v git >/dev/null 2>&1; then
    echo "Error: git is required to download OCA/web." >&2
    exit 1
fi

if ! docker compose ps --status running --services | grep -qx "odoo"; then
    echo "Error: Odoo service is not running. Start it first with ./scripts/start.sh" >&2
    exit 1
fi

TMP_DIR="$(mktemp -d)"
cleanup() {
    rm -rf "${TMP_DIR}"
}
trap cleanup EXIT

echo "Fetching web_responsive from ${OCA_REPO} (branch ${OCA_BRANCH})..."
git clone --depth 1 --filter=blob:none --sparse --branch "${OCA_BRANCH}" "${OCA_REPO}" "${TMP_DIR}/oca-web"
git -C "${TMP_DIR}/oca-web" sparse-checkout set web_responsive

if [ ! -f "${TMP_DIR}/oca-web/web_responsive/__manifest__.py" ]; then
    echo "Error: web_responsive not found on branch '${OCA_BRANCH}'." >&2
    exit 1
fi

rm -rf "${TARGET_DIR}"
cp -r "${TMP_DIR}/oca-web/web_responsive" "${TARGET_DIR}"

echo "Installing web_responsive into database '${DB_NAME}'..."
docker compose exec -T odoo odoo -d "${DB_NAME}" -i web_responsive --http-port=8070 --stop-after-init

echo "Restarting Odoo service..."
docker compose restart odoo

echo "web_responsive installed."
echo "Open http://localhost:8069, hard-refresh (Ctrl+Shift+R), and click the top-left 9-dots icon for the App Icon Grid."
