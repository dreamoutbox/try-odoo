import io
import json
import unittest
import urllib.error
from unittest.mock import MagicMock, patch

from odoo_api_error import OdooApiError
from odoo_client import OdooClient
from odoo_config import OdooConfig
from odoo_method import OdooMethod
from odoo_model import OdooModel


class OdooClientTest(unittest.TestCase):
    """Unit tests for OdooClient request formatting and error handling."""

    def setUp(self) -> None:
        self.config = OdooConfig(
            base_url="http://localhost:8069",
            database="odoo_dev",
            api_key="test-secret-key",
        )
        self.client = OdooClient(self.config)

    @patch("odoo_client.urllib.request.urlopen")
    def test_create_sends_bearer_header_and_vals_list(self, mock_urlopen: MagicMock) -> None:
        """Verify create() calls /json/2/<model>/create with expected headers and body."""
        response = MagicMock()
        response.read.return_value = b"[42]"
        mock_urlopen.return_value.__enter__.return_value = response

        created_id = self.client.create(OdooModel.TODO_TASK, {"name": "Write tests"})

        self.assertEqual(created_id, 42)
        request = mock_urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "http://localhost:8069/json/2/todo.task/create")
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-secret-key")
        self.assertEqual(request.get_header("X-odoo-database"), "odoo_dev")
        self.assertEqual(json.loads(request.data.decode("utf-8")), {"vals_list": [{"name": "Write tests"}]})

    @patch("odoo_client.urllib.request.urlopen")
    def test_write_passes_ids_and_vals(self, mock_urlopen: MagicMock) -> None:
        """Verify write() includes record ids and vals in the JSON payload."""
        response = MagicMock()
        response.read.return_value = b"true"
        mock_urlopen.return_value.__enter__.return_value = response

        ok = self.client.write(OdooModel.TODO_TASK, [42], {"name": "Updated"})

        self.assertTrue(ok)
        request = mock_urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "http://localhost:8069/json/2/todo.task/write")
        self.assertEqual(
            json.loads(request.data.decode("utf-8")),
            {"ids": [42], "vals": {"name": "Updated"}},
        )

    @patch("odoo_client.urllib.request.urlopen")
    def test_http_error_raises_odoo_api_error_with_message(self, mock_urlopen: MagicMock) -> None:
        """Verify HTTP errors are wrapped in OdooApiError with Odoo's JSON message."""
        error_body = io.BytesIO(json.dumps({"message": "Access Denied"}).encode("utf-8"))
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url="http://localhost:8069/json/2/todo.task/search_read",
            code=403,
            msg="Forbidden",
            hdrs=None,
            fp=error_body,
        )

        with self.assertRaises(OdooApiError) as ctx:
            self.client.call(OdooModel.TODO_TASK, OdooMethod.SEARCH_READ, domain=[])

        self.assertEqual(ctx.exception.status_code, 403)
        self.assertEqual(ctx.exception.message, "Access Denied")


if __name__ == "__main__":
    unittest.main()
