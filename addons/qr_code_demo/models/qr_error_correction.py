from enum import Enum

import qrcode


class QrErrorCorrection(str, Enum):
    """Supported QR code error correction levels."""

    LOW = "L"
    MEDIUM = "M"
    QUARTILE = "Q"
    HIGH = "H"

    @classmethod
    def selection(cls) -> list[tuple[str, str]]:
        """Return Odoo Selection choices for QR error correction levels.

        Returns:
            list[tuple[str, str]]: Pairs of (stored_value, display_label).

        Example:
            error_correction = fields.Selection(selection=QrErrorCorrection.selection())
        """
        labels = {
            cls.LOW: "Low (7%)",
            cls.MEDIUM: "Medium (15%)",
            cls.QUARTILE: "Quartile (25%)",
            cls.HIGH: "High (30%)",
        }
        return [(member.value, labels[member]) for member in cls]

    def to_qrcode_constant(self) -> int:
        """Map this enum member to the corresponding qrcode library constant.

        Returns:
            int: Constant from qrcode.constants.

        Example:
            level = QrErrorCorrection(record.error_correction).to_qrcode_constant()
        """
        mapping = {
            QrErrorCorrection.LOW: qrcode.constants.ERROR_CORRECT_L,
            QrErrorCorrection.MEDIUM: qrcode.constants.ERROR_CORRECT_M,
            QrErrorCorrection.QUARTILE: qrcode.constants.ERROR_CORRECT_Q,
            QrErrorCorrection.HIGH: qrcode.constants.ERROR_CORRECT_H,
        }
        return mapping[self]
