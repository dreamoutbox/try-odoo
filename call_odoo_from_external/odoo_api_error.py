class OdooApiError(RuntimeError):
    """Raised when an Odoo JSON-RPC API request returns an HTTP or RPC error."""

    def __init__(
        self,
        status_code: int,
        model: str,
        method: str,
        message: str,
    ) -> None:
        """Store error context from a failed Odoo API call.

        Parameters:
            status_code (int): HTTP status code returned by Odoo.
            model (str): Target Odoo model name.
            method (str): Target Odoo method name.
            message (str): Human-readable error message from Odoo or the transport.

        Example:
            raise OdooApiError(401, "todo.task", "search_read", "Unauthorized")
        """
        self.status_code = status_code
        self.model = model
        self.method = method
        self.message = message
        super().__init__(
            f"Odoo API error ({status_code}) on {model}.{method}: {message}"
        )
