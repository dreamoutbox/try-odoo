from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tools.binary import BinaryBytes

from ..models.file_upload_item import MAX_FILE_SIZE_BYTES


@tagged("post_install", "-at_install")
class TestFileUploadItem(TransactionCase):
    """Unit tests for file.upload.item upload metadata, validation, and attachments."""

    def test_single_file_upload_computes_metadata(self) -> None:
        """Verify uploading a valid file computes byte size and display label.

        Parameters:
            self (TestFileUploadItem): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /file_upload_demo --http-port=8070 --stop-after-init
        """
        payload = b"hello odoo 20"
        item = self.env["file.upload.item"].create({
            "name": "Sample Note",
            "file_name": "note.txt",
            "file_data": BinaryBytes(payload, filename="note.txt"),
        })

        self.assertEqual(item.file_size, len(payload))
        self.assertEqual(item.file_size_display, f"{len(payload)} B")
        self.assertEqual(item.uploaded_by_id, self.env.user)

    def test_disallowed_extension_raises_validation_error(self) -> None:
        """Verify uploading an unsupported file extension is rejected.

        Parameters:
            self (TestFileUploadItem): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /file_upload_demo --http-port=8070 --stop-after-init
        """
        with self.assertRaises(ValidationError):
            self.env["file.upload.item"].create({
                "name": "Blocked Script",
                "file_name": "payload.exe",
                "file_data": BinaryBytes(b"binary", filename="payload.exe"),
            })

    def test_oversized_file_raises_validation_error(self) -> None:
        """Verify uploading a file larger than MAX_FILE_SIZE_BYTES is rejected.

        Parameters:
            self (TestFileUploadItem): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /file_upload_demo --http-port=8070 --stop-after-init
        """
        oversized = b"a" * (MAX_FILE_SIZE_BYTES + 1)
        with self.assertRaises(ValidationError):
            self.env["file.upload.item"].create({
                "name": "Too Large",
                "file_name": "big.txt",
                "file_data": BinaryBytes(oversized, filename="big.txt"),
            })

    def test_multiple_attachments_link(self) -> None:
        """Verify multiple ir.attachment records can be attached to an item.

        Parameters:
            self (TestFileUploadItem): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /file_upload_demo --http-port=8070 --stop-after-init
        """
        attachments = self.env["ir.attachment"].create([
            {"name": "first.txt", "raw": b"one"},
            {"name": "second.txt", "raw": b"two"},
        ])
        item = self.env["file.upload.item"].create({
            "name": "Bundle",
            "attachment_ids": [(6, 0, attachments.ids)],
        })

        self.assertEqual(len(item.attachment_ids), 2)
        self.assertEqual(item.display_filenames, "first.txt, second.txt")
        self.assertEqual(item.file_size, len(b"one") + len(b"two"))

    def test_save_and_cancel_actions_return_list_action(self) -> None:
        """Verify Save and Cancel buttons return the uploads window action.

        Parameters:
            self (TestFileUploadItem): Odoo test case instance.

        Example:
            Run via: odoo -d odoo_dev --test-tags /file_upload_demo --http-port=8070 --stop-after-init
        """
        item = self.env["file.upload.item"].create({"name": "Navigation Test"})

        save_action = item.action_save()
        cancel_action = item.action_cancel()

        self.assertEqual(save_action["res_model"], "file.upload.item")
        self.assertEqual(cancel_action["res_model"], "file.upload.item")
