import io

import qrcode

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.binary import BinaryBytes

from .qr_error_correction import QrErrorCorrection

MIN_BOX_SIZE = 2
MAX_BOX_SIZE = 40
DEFAULT_BOX_SIZE = 10
DEFAULT_BORDER = 4


class QrCodeItem(models.Model):
    """Generates and stores a QR code PNG using the external qrcode package."""

    _name = "qr.code.item"
    _description = "QR Code Item"
    _order = "create_date desc, id desc"

    name = fields.Char(string="Label", required=True)
    content = fields.Text(string="Text or URL", required=True)
    error_correction = fields.Selection(
        selection=QrErrorCorrection.selection(),
        string="Error Correction",
        default=QrErrorCorrection.MEDIUM.value,
        required=True,
    )
    box_size = fields.Integer(
        string="Box Size (px)",
        default=DEFAULT_BOX_SIZE,
        required=True,
    )
    qr_image = fields.Image(
        string="QR Code",
        compute="_compute_qr_image",
        store=True,
        readonly=True,
    )

    @api.constrains("box_size")
    def _check_box_size(self) -> None:
        """Ensure box_size stays within reasonable pixel bounds.

        Parameters:
            self (QrCodeItem): Recordset of QR code items being validated.

        Raises:
            ValidationError: If box_size is outside [MIN_BOX_SIZE, MAX_BOX_SIZE].

        Example:
            env["qr.code.item"].create({"name": "Bad", "content": "x", "box_size": 0})
        """
        for record in self:
            if not (MIN_BOX_SIZE <= record.box_size <= MAX_BOX_SIZE):
                raise ValidationError(
                    _("Box size must be between %(min)s and %(max)s.")
                    % {"min": MIN_BOX_SIZE, "max": MAX_BOX_SIZE}
                )

    @api.depends("content", "error_correction", "box_size")
    def _compute_qr_image(self) -> None:
        """Render the QR code as a PNG BinaryBytes value whenever inputs change.

        Parameters:
            self (QrCodeItem): Recordset of QR code items to render.

        Example:
            item = env["qr.code.item"].create({"name": "Home", "content": "https://odoo.com"})
            assert item.qr_image.content.startswith(b"\\x89PNG")
        """
        for record in self:
            if not record.content:
                record.qr_image = False
                continue

            level = QrErrorCorrection(
                record.error_correction or QrErrorCorrection.MEDIUM.value
            ).to_qrcode_constant()
            box_size = max(MIN_BOX_SIZE, min(record.box_size or DEFAULT_BOX_SIZE, MAX_BOX_SIZE))

            qr = qrcode.QRCode(
                version=None,
                error_correction=level,
                box_size=box_size,
                border=DEFAULT_BORDER,
            )
            qr.add_data(record.content)
            qr.make(fit=True)

            buffer = io.BytesIO()
            qr.make_image(fill_color="black", back_color="white").save(
                buffer, format="PNG"
            )
            filename = f"qr-{record.id or 'preview'}.png"
            record.qr_image = BinaryBytes(buffer.getvalue(), filename=filename)
