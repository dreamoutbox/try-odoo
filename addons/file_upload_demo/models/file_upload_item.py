import base64
from pathlib import Path

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from .allowed_extension import AllowedExtension

MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024
BYTES_PER_KILOBYTE = 1024
BYTES_PER_MEGABYTE = 1024 * 1024


def decoded_byte_size(encoded_data: bytes | str | bool) -> int:
    """Return the decoded byte length of an Odoo Binary field value.

    Parameters:
        encoded_data (bytes | str | bool): Base64-encoded binary field value or False.

    Returns:
        int: Number of raw bytes after base64 decoding (0 when empty).

    Example:
        decoded_byte_size(base64.b64encode(b"hello"))  # 5
    """
    if not encoded_data:
        return 0
    return len(base64.b64decode(encoded_data))


def format_byte_size(byte_count: int) -> str:
    """Format a byte count into a human-readable size string.

    Parameters:
        byte_count (int): Non-negative file size in bytes.

    Returns:
        str: Formatted size label (B, KB, or MB).

    Example:
        format_byte_size(2048)  # "2.0 KB"
    """
    if byte_count >= BYTES_PER_MEGABYTE:
        return f"{byte_count / BYTES_PER_MEGABYTE:.1f} MB"
    if byte_count >= BYTES_PER_KILOBYTE:
        return f"{byte_count / BYTES_PER_KILOBYTE:.1f} KB"
    return f"{byte_count} B"


class FileUploadItem(models.Model):
    """Demonstrates single Binary upload and multi-file ir.attachment uploads."""

    _name = "file.upload.item"
    _description = "Uploaded File Item"
    _order = "create_date desc, id desc"

    name = fields.Char(string="Title", required=True)
    notes = fields.Text(string="Description")
    uploaded_by_id = fields.Many2one(
        comodel_name="res.users",
        string="Uploaded By",
        default=lambda self: self.env.user,
        readonly=True,
    )

    # Single-file upload stored in Odoo's filestore via attachment=True.
    # In Odoo 18, fields.Binary stores and returns base64-encoded bytes (or False).
    file_data = fields.Binary(string="Primary File", attachment=True)
    file_name = fields.Char(string="Filename")
    file_size = fields.Integer(
        string="Size (Bytes)",
        compute="_compute_file_metadata",
        store=True,
    )
    file_size_display = fields.Char(
        string="File Size",
        compute="_compute_file_metadata",
        store=True,
    )

    # Multi-file upload using standard ir.attachment records.
    attachment_ids = fields.Many2many(
        comodel_name="ir.attachment",
        relation="file_upload_item_attachment_rel",
        column1="item_id",
        column2="attachment_id",
        string="Additional Attachments",
    )
    display_filenames = fields.Char(
        string="Files",
        compute="_compute_display_filenames",
        store=True,
    )

    @api.depends("file_name", "file_data", "attachment_ids", "attachment_ids.name")
    def _compute_display_filenames(self) -> None:
        """Build a combined comma-separated list of primary and multi-upload filenames.

        Parameters:
            self (FileUploadItem): Recordset of upload items to compute.

        Example:
            assert item.display_filenames == "first.txt, second.txt"
        """
        for record in self:
            names = []
            primary_name = record.file_name or ""
            if primary_name:
                names.append(primary_name)
            names.extend(att.name for att in record.attachment_ids if att.name)
            record.display_filenames = ", ".join(names)

    def _primary_file_size(self) -> int:
        """Read primary file_data with bin_size=False and return its decoded byte size.

        web_save() sets bin_size=True in context, which makes Binary fields return a
        human-readable size label (e.g. b'1.23 Kb') instead of base64 content.

        Parameters:
            self (FileUploadItem): Single upload item record.

        Returns:
            int: Decoded byte length of file_data (0 when empty).

        Example:
            size = record._primary_file_size()
        """
        self.ensure_one()
        return decoded_byte_size(self.with_context(bin_size=False).file_data)

    @api.depends("file_data", "attachment_ids", "attachment_ids.file_size")
    def _compute_file_metadata(self) -> None:
        """Compute total byte length and display label across primary and attached files.

        Parameters:
            self (FileUploadItem): Recordset of upload items to compute.

        Example:
            item.file_data = base64.b64encode(b"hello")
            assert item.file_size == 5
        """
        for record in self:
            primary_size = record._primary_file_size()
            attachments_size = sum(record.attachment_ids.mapped("file_size"))
            total_size = primary_size + attachments_size
            record.file_size = total_size
            record.file_size_display = format_byte_size(total_size)

    @api.constrains("file_data", "file_name")
    def _check_file_upload(self) -> None:
        """Validate uploaded file extension and maximum size limit.

        Parameters:
            self (FileUploadItem): Recordset of upload items being validated.

        Raises:
            ValidationError: If extension is disallowed or file exceeds MAX_FILE_SIZE_BYTES.

        Example:
            env["file.upload.item"].create({
                "name": "Bad",
                "file_name": "a.exe",
                "file_data": base64.b64encode(b"data"),
            })
        """
        allowed = AllowedExtension.values()
        for record in self:
            if not record.file_data:
                continue

            if record._primary_file_size() > MAX_FILE_SIZE_BYTES:
                raise ValidationError(
                    _("File exceeds the maximum allowed size of %s.")
                    % format_byte_size(MAX_FILE_SIZE_BYTES)
                )

            resolved_name = record.file_name
            if not resolved_name:
                continue

            extension = Path(resolved_name).suffix.lower()
            if extension not in allowed:
                supported = ", ".join(sorted(allowed))
                raise ValidationError(
                    _("Unsupported file type '%(ext)s'. Allowed types: %(types)s.")
                    % {"ext": extension or "(none)", "types": supported}
                )

    def _return_to_list_action(self) -> dict:
        """Return the window action that navigates back to the uploads list view.

        Parameters:
            self (FileUploadItem): Recordset of upload items.

        Returns:
            dict: Action dictionary for file_upload_demo.action_file_upload_item.

        Example:
            return self._return_to_list_action()
        """
        return self.env["ir.actions.actions"]._for_xml_id(
            "file_upload_demo.action_file_upload_item"
        )

    def action_save(self) -> dict:
        """Save the current upload item and return to the uploads list view.

        Parameters:
            self (FileUploadItem): Recordset saved by the form button handler.

        Returns:
            dict: Window action redirecting to the uploads list view.

        Example:
            action = item.action_save()
        """
        return self._return_to_list_action()

    def action_cancel(self) -> dict:
        """Return to the uploads list view without further changes.

        Parameters:
            self (FileUploadItem): Recordset for the active form view.

        Returns:
            dict: Window action redirecting to the uploads list view.

        Example:
            action = item.action_cancel()
        """
        return self._return_to_list_action()
