import os
from dataclasses import dataclass

DEFAULT_ODOO_URL = "http://localhost:8069"
DEFAULT_ODOO_DB = "odoo_dev"
DEFAULT_ODOO_USER = "admin"
DEFAULT_TIMEOUT_SECONDS = 30.0


@dataclass(frozen=True)
class OdooConfig:
    """Connection settings for calling Odoo 18's JSON-RPC API (/jsonrpc)."""

    base_url: str
    database: str
    api_key: str
    username: str = DEFAULT_ODOO_USER
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS

    @classmethod
    def from_env(cls) -> "OdooConfig":
        """Build configuration from ODOO_URL, ODOO_DB, ODOO_USER, and ODOO_API_KEY env vars.

        Parameters:
            cls (type[OdooConfig]): Config class to instantiate.

        Returns:
            OdooConfig: Validated configuration instance.

        Raises:
            ValueError: If ODOO_API_KEY is missing or empty.

        Example:
            config = OdooConfig.from_env()
        """
        api_key = os.environ.get("ODOO_API_KEY", "").strip()
        if not api_key:
            raise ValueError(
                "ODOO_API_KEY is required. Generate one in Odoo (My Profile -> "
                "Account Security -> New API Key) or run ./call_odoo_from_external/start.sh."
            )

        base_url = os.environ.get("ODOO_URL", DEFAULT_ODOO_URL).rstrip("/")
        database = os.environ.get("ODOO_DB", DEFAULT_ODOO_DB).strip()
        username = os.environ.get("ODOO_USER", DEFAULT_ODOO_USER).strip()
        timeout_raw = os.environ.get("ODOO_TIMEOUT", str(DEFAULT_TIMEOUT_SECONDS))
        return cls(
            base_url=base_url,
            database=database,
            api_key=api_key,
            username=username,
            timeout_seconds=float(timeout_raw),
        )
