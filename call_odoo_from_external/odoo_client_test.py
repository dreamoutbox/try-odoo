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


def _jsonrpc_response(result: object) -> MagicMock:
    response = MagicMock()
    response.read.return_value = json.dumps(
        {"jsonrpc": "2.0", "id": 1, "result": result}
    ).encode("utf-8")
    cm = MagicMock()
    cm.__enter__.return_value = response
    return cm


class OdooClientTest(unittest.TestCase):
    """Unit tests for OdooClient JSON-RPC request formatting and error handling."""

    def setUp(self) -> None:
        self.config = OdooConfig(
            base_url="http://localhost:8069",
            database="odoo_dev",
            api_key="test-secret-key",
            username="admin",
        )
        self.client = OdooClient(self.config)

    @patch("odoo_client.urllib.request.urlopen")
    def test_create_authenticates_then_calls_execute_kw(
        self, mock_urlopen: MagicMock
    ) -> None:
        """Verify create() authenticates via common.authenticate and caches uid."""
        mock_urlopen.side_effect = [
            _jsonrpc_response(2),
            _jsonrpc_response(42),
            _jsonrpc_response(43),
        ]

        created_id = self.client.create(OdooModel.TODO_TASK, {"name": "Write tests"})
        second_id = self.client.create(OdooModel.TODO_TASK, {"name": "Second task"})

        self.assertEqual(created_id, 42)
        self.assertEqual(second_id, 43)
        self.assertEqual(mock_urlopen.call_count, 3)

        auth_req = mock_urlopen.call_args_list[0].args[0]
        self.assertEqual(auth_req.full_url, "http://localhost:8069/jsonrpc")
        auth_body = json.loads(auth_req.data.decode("utf-8"))
        self.assertEqual(auth_body["params"]["service"], "common")
        self.assertEqual(auth_body["params"]["method"], "authenticate")
        self.assertEqual(
            auth_body["params"]["args"],
            ["odoo_dev", "admin", "test-secret-key", {}],
        )

        create_req = mock_urlopen.call_args_list[1].args[0]
        create_body = json.loads(create_req.data.decode("utf-8"))
        self.assertEqual(create_body["params"]["service"], "object")
        self.assertEqual(create_body["params"]["method"], "execute_kw")
        self.assertEqual(
            create_body["params"]["args"],
            [
                "odoo_dev",
                2,
                "test-secret-key",
                "todo.task",
                "create",
                [[{"name": "Write tests"}]],
                {},
            ],
        )

    @patch("odoo_client.urllib.request.urlopen")
    def test_write_passes_ids_and_vals_in_execute_kw(
        self, mock_urlopen: MagicMock
    ) -> None:
        """Verify write() passes [ids, vals] as execute_kw positional args."""
        mock_urlopen.side_effect = [
            _jsonrpc_response(2),
            _jsonrpc_response(True),
        ]

        ok = self.client.write(OdooModel.TODO_TASK, [42], {"name": "Updated"})

        self.assertTrue(ok)
        write_req = mock_urlopen.call_args_list[1].args[0]
        write_body = json.loads(write_req.data.decode("utf-8"))
        self.assertEqual(
            write_body["params"]["args"],
            [
                "odoo_dev",
                2,
                "test-secret-key",
                "todo.task",
                "write",
                [[42], {"name": "Updated"}],
                {},
            ],
        )

    @patch("odoo_client.urllib.request.urlopen")
    def test_jsonrpc_error_raises_odoo_api_error_with_message(
        self, mock_urlopen: MagicMock
    ) -> None:
        """Verify JSON-RPC error objects raise OdooApiError with Odoo's message."""
        error_response = MagicMock()
        error_response.read.return_value = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "error": {
                    "code": 200,
                    "message": "Odoo Server Error",
                    "data": {"message": "Access Denied"},
                },
            }
        ).encode("utf-8")
        cm = MagicMock()
        cm.__enter__.return_value = error_response
        mock_urlopen.side_effect = [_jsonrpc_response(2), cm]

        with self.assertRaises(OdooApiError) as ctx:
            self.client.call(OdooModel.TODO_TASK, OdooMethod.SEARCH_READ, args=[[]])

        self.assertEqual(ctx.exception.status_code, 200)
        self.assertEqual(ctx.exception.message, "Access Denied")

    @patch("odoo_client.urllib.request.urlopen")
    def test_http_error_raises_odoo_api_error(
        self, mock_urlopen: MagicMock
    ) -> None:
        """Verify HTTP errors are wrapped in OdooApiError."""
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url="http://localhost:8069/jsonrpc",
            code=500,
            msg="Internal Server Error",
            hdrs=None,
            fp=io.BytesIO(b"Server Error"),
        )

        with self.assertRaises(OdooApiError) as ctx:
            self.client.authenticate()

        self.assertEqual(ctx.exception.status_code, 500)
        self.assertEqual(ctx.exception.message, "Server Error")


if __name__ == "__main__":
    unittest.main()
