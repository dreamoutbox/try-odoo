import sys
from pathlib import Path

from odoo_api_error import OdooApiError
from odoo_client import OdooClient
from odoo_config import OdooConfig
from qr_code_demo import run_qr_code_demo
from todo_demo import run_todo_crud_demo


def main() -> int:
    """Run the external Odoo 18 API demos for Todo CRUD and QR Code creation.

    Returns:
        int: Process exit code (0 on success, 1 on configuration or API error).

    Example:
        python3 main.py
    """
    try:
        config = OdooConfig.from_env()
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    print(f"Connecting to {config.base_url} (db={config.database})")
    client = OdooClient(config)
    output_dir = Path(__file__).resolve().parent / "output"

    try:
        run_todo_crud_demo(client)
        run_qr_code_demo(client, output_dir)
    except OdooApiError as exc:
        print(f"API call failed: {exc}", file=sys.stderr)
        return 1

    print("\nAll external API demos completed successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
