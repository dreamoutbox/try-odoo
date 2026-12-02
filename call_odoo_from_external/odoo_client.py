import json
import urllib.error
import urllib.request
from typing import Any

from odoo_api_error import OdooApiError
from odoo_config import OdooConfig
from odoo_method import OdooMethod
from odoo_model import OdooModel

JSONRPC_PATH = "/jsonrpc"


class OdooClient:
    """Minimal zero-dependency client for Odoo 18's POST /jsonrpc API."""

    def __init__(self, config: OdooConfig) -> None:
        """Initialize the client with connection, username, and API key settings.

        Parameters:
            config (OdooConfig): Base URL, database name, username, API key, and timeout.

        Example:
            client = OdooClient(OdooConfig.from_env())
        """
        self._config = config
        self._uid: int | None = None
        self._request_id = 0

    def authenticate(self) -> int:
        """Authenticate against Odoo's common.authenticate JSON-RPC service.

        Returns:
            int: Authenticated Odoo user ID.

        Raises:
            OdooApiError: If authentication fails or returns a falsy user ID.

        Example:
            uid = client.authenticate()
        """
        uid = self._jsonrpc(
            "common",
            "authenticate",
            [self._config.database, self._config.username, self._config.api_key, {}],
            model_label="res.users",
            method_label="authenticate",
        )
        if not uid:
            raise OdooApiError(
                status_code=401,
                model="res.users",
                method="authenticate",
                message="Authentication failed for configured user and API key.",
            )
        self._uid = int(uid)
        return self._uid

    def call(
        self,
        model: OdooModel | str,
        method: OdooMethod | str,
        *,
        ids: list[int] | None = None,
        args: list[Any] | None = None,
        context: dict[str, Any] | None = None,
        **params: Any,
    ) -> Any:
        """Invoke a public Odoo model method via JSON-RPC object.execute_kw.

        Parameters:
            model (OdooModel | str): Odoo model technical name (e.g. "todo.task").
            method (OdooMethod | str): Public method name (e.g. "search_read").
            ids (list[int] | None): Record IDs prepended to positional args for recordset methods.
            args (list[Any] | None): Additional positional arguments for execute_kw.
            context (dict[str, Any] | None): Optional Odoo execution context overrides.
            **params (Any): Keyword arguments passed to execute_kw.

        Returns:
            Any: Decoded JSON-RPC result returned by Odoo.

        Raises:
            OdooApiError: If Odoo responds with an HTTP error or JSON-RPC error payload.

        Example:
            task_id = client.call(OdooModel.TODO_TASK, OdooMethod.CREATE, args=[[{"name": "Demo"}]])
        """
        uid = self._uid if self._uid is not None else self.authenticate()
        model_name = str(model)
        method_name = str(method)

        positional: list[Any] = []
        if ids is not None:
            positional.append(ids)
        if args is not None:
            positional.extend(args)

        kwargs: dict[str, Any] = dict(params)
        if context is not None:
            kwargs["context"] = context

        return self._jsonrpc(
            "object",
            "execute_kw",
            [
                self._config.database,
                uid,
                self._config.api_key,
                model_name,
                method_name,
                positional,
                kwargs,
            ],
            model_label=model_name,
            method_label=method_name,
        )

    def create(self, model: OdooModel | str, values: dict[str, Any]) -> int:
        """Create a single record and return its database ID.

        Parameters:
            model (OdooModel | str): Target Odoo model name.
            values (dict[str, Any]): Field values for the new record.

        Returns:
            int: Newly created record ID.

        Example:
            task_id = client.create(OdooModel.TODO_TASK, {"name": "Buy milk"})
        """
        created_ids = self.call(model, OdooMethod.CREATE, args=[[values]])
        if isinstance(created_ids, list):
            return int(created_ids[0])
        return int(created_ids)

    def read(
        self,
        model: OdooModel | str,
        record_ids: list[int],
        fields: list[str],
    ) -> list[dict[str, Any]]:
        """Read specific fields for the given record IDs.

        Parameters:
            model (OdooModel | str): Target Odoo model name.
            record_ids (list[int]): Record IDs to fetch.
            fields (list[str]): Field names to include in each returned dict.

        Returns:
            list[dict[str, Any]]: List of record dictionaries.

        Example:
            rows = client.read(OdooModel.TODO_TASK, [1], ["name", "state"])
        """
        return self.call(model, OdooMethod.READ, ids=record_ids, fields=fields)

    def search_read(
        self,
        model: OdooModel | str,
        domain: list[Any],
        fields: list[str],
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Search records matching a domain and return requested fields.

        Parameters:
            model (OdooModel | str): Target Odoo model name.
            domain (list[Any]): Odoo search domain filter.
            fields (list[str]): Field names to return.
            limit (int): Maximum number of records to return.

        Returns:
            list[dict[str, Any]]: Matching record dictionaries.

        Example:
            tasks = client.search_read(OdooModel.TODO_TASK, [], ["name", "state"], limit=5)
        """
        return self.call(
            model,
            OdooMethod.SEARCH_READ,
            args=[domain],
            fields=fields,
            limit=limit,
        )

    def write(
        self,
        model: OdooModel | str,
        record_ids: list[int],
        values: dict[str, Any],
    ) -> bool:
        """Update fields on existing records.

        Parameters:
            model (OdooModel | str): Target Odoo model name.
            record_ids (list[int]): Record IDs to update.
            values (dict[str, Any]): Field values to write.

        Returns:
            bool: True when Odoo confirms the write succeeded.

        Example:
            client.write(OdooModel.TODO_TASK, [1], {"priority": "2"})
        """
        return bool(self.call(model, OdooMethod.WRITE, ids=record_ids, args=[values]))

    def unlink(self, model: OdooModel | str, record_ids: list[int]) -> bool:
        """Delete existing records by ID.

        Parameters:
            model (OdooModel | str): Target Odoo model name.
            record_ids (list[int]): Record IDs to delete.

        Returns:
            bool: True when Odoo confirms the records were deleted.

        Example:
            client.unlink(OdooModel.TODO_TASK, [1])
        """
        return bool(self.call(model, OdooMethod.UNLINK, ids=record_ids))

    def _jsonrpc(
        self,
        service: str,
        method: str,
        args: list[Any],
        *,
        model_label: str,
        method_label: str,
    ) -> Any:
        self._request_id += 1
        payload = {
            "jsonrpc": "2.0",
            "method": "call",
            "params": {
                "service": service,
                "method": method,
                "args": args,
            },
            "id": self._request_id,
        }
        url = f"{self._config.base_url}{JSONRPC_PATH}"
        request = urllib.request.Request(
            url=url,
            data=json.dumps(payload).encode("utf-8"),
            headers=self._build_headers(),
            method="POST",
        )

        try:
            with urllib.request.urlopen(
                request, timeout=self._config.timeout_seconds
            ) as response:
                raw_body = response.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            error_message = self._extract_http_error_message(exc)
            raise OdooApiError(
                status_code=exc.code,
                model=model_label,
                method=method_label,
                message=error_message,
            ) from exc

        parsed = json.loads(raw_body) if raw_body else {}
        if isinstance(parsed, dict) and parsed.get("error"):
            error_obj = parsed["error"]
            error_message = self._extract_rpc_error_message(error_obj)
            status_code = int(error_obj.get("code", 500)) if isinstance(error_obj, dict) else 500
            raise OdooApiError(
                status_code=status_code,
                model=model_label,
                method=method_label,
                message=error_message,
            )
        return parsed.get("result") if isinstance(parsed, dict) else None

    @staticmethod
    def _build_headers() -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "User-Agent": "try-odoo-external-client/1.0",
        }

    @staticmethod
    def _extract_http_error_message(exc: urllib.error.HTTPError) -> str:
        raw_body = exc.read().decode("utf-8", errors="replace")
        return raw_body or str(exc.reason)

    @staticmethod
    def _extract_rpc_error_message(error_obj: Any) -> str:
        if not isinstance(error_obj, dict):
            return str(error_obj)
        data = error_obj.get("data")
        if isinstance(data, dict) and data.get("message"):
            return str(data["message"])
        if error_obj.get("message"):
            return str(error_obj["message"])
        return json.dumps(error_obj)
