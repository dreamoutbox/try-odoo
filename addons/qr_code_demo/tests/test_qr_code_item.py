import base64

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged

from ..models.qr_code_item import MAX_BOX_SIZE
from ..models.qr_error_correction import QrErrorCorrection

PNG_MAGIC_HEADER = b"\x89PNG\r\n\x1a\n"


@tagged("post_install", "-at_install")
class TestQrCodeItem(TransactionCase):
    """Unit tests for qr.code.item PNG generation, validation, and menu visibility."""

    def test_qr_image_generated_as_png(self) -> None:
        """Verify creating a qr.code.item generates a valid PNG image via qrcode.

        Parameters:
            self (TestQrCodeItem): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /qr_code_demo --http-port=8070 --stop-after-init
        """
        item = self.env["qr.code.item"].create({
            "name": "Odoo Website",
            "content": "https://www.odoo.com",
            "error_correction": QrErrorCorrection.HIGH.value,
        })

        self.assertTrue(item.qr_image)
        self.assertTrue(base64.b64decode(item.qr_image).startswith(PNG_MAGIC_HEADER))

    def test_invalid_box_size_raises_validation_error(self) -> None:
        """Verify out-of-range box_size is rejected by the model constraint.

        Parameters:
            self (TestQrCodeItem): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /qr_code_demo --http-port=8070 --stop-after-init
        """
        with self.assertRaises(ValidationError):
            self.env["qr.code.item"].create({
                "name": "Too Big",
                "content": "https://example.com",
                "box_size": MAX_BOX_SIZE + 1,
            })

    def test_qr_menu_visible_to_internal_user(self) -> None:
        """Verify QR Codes root menu is visible in the app switcher.

        Parameters:
            self (TestQrCodeItem): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /qr_code_demo --http-port=8070 --stop-after-init
        """
        admin_user = self.env.ref("base.user_admin")
        root_menu = self.env.ref("qr_code_demo.menu_qr_code_root")
        visible_menus = self.env["ir.ui.menu"].with_user(admin_user)._visible_menu_ids()
        self.assertIn(root_menu.id, visible_menus)
