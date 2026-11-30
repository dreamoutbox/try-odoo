import json
import urllib.error
import urllib.request
from typing import Any

from odoo_api_error import OdooApiError
from odoo_config import OdooConfig
from odoo_method import OdooMethod
from odoo_model import OdooModel

JSON_2_PREFIX = "/json/2"


class OdooClient:
    """Minimal zero-dependency client for Odoo 20's POST /json/2/<model>/<method> API."""

    def __init__(self, config: OdooConfig) -> None:
        """Initialize the client with connection and Bearer API key settings.

        Parameters:
            config (OdooConfig): Base URL, database name, API key, and timeout.

        Example:
            client = OdooClient(OdooConfig.from_env())
        """
        self._config = config

    def call(
        self,
        model: OdooModel | str,
        method: OdooMethod | str,
        *,
        ids: list[int] | None = None,
        context: dict[str, Any] | None = None,
        **params: Any,
    ) -> Any:
        """Invoke a public Odoo model method via POST /json/2/<model>/<method>.

        Parameters:
            model (OdooModel | str): Odoo model technical name (e.g. "todo.task").
            method (OdooMethod | str): Public method name (e.g. "search_read").
            ids (list[int] | None): Record IDs for recordset methods. Omit for @api.model methods.
            context (dict[str, Any] | None): Optional Odoo execution context overrides.
            **params (Any): Keyword arguments accepted by the target Odoo method.

        Returns:
            Any: Decoded JSON response returned by Odoo.

        Raises:
            OdooApiError: If Odoo responds with an HTTP 4xx/5xx error.

        Example:
            ids = client.call(OdooModel.TODO_TASK, OdooMethod.CREATE, vals_list=[{"name": "Demo"}])
        """
        model_name = str(model)
        method_name = str(method)
        url = f"{self._config.base_url}{JSON_2_PREFIX}/{model_name}/{method_name}"

        payload: dict[str, Any] = dict(params)
        if ids is not None:
            payload["ids"] = ids
        if context is not None:
            payload["context"] = context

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
                return json.loads(raw_body) if raw_body else None
        except urllib.error.HTTPError as exc:
            error_message = self._extract_error_message(exc)
            raise OdooApiError(
                status_code=exc.code,
                model=model_name,
                method=method_name,
                message=error_message,
            ) from exc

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
        created_ids = self.call(model, OdooMethod.CREATE, vals_list=[values])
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
            domain=domain,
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
        return bool(self.call(model, OdooMethod.WRITE, ids=record_ids, vals=values))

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

    def _build_headers(self) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self._config.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "try-odoo-external-client/1.0",
        }
        if self._config.database:
            headers["X-Odoo-Database"] = self._config.database
        return headers

    @staticmethod
    def _extract_error_message(exc: urllib.error.HTTPError) -> str:
        raw_body = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw_body)
        except json.JSONDecodeError:
            return raw_body or exc.reason
        if isinstance(parsed, dict) and parsed.get("message"):
            return str(parsed["message"])
        return raw_body or exc.reason
