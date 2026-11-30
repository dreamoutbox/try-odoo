import base64
from pathlib import Path

from odoo_client import OdooClient
from odoo_model import OdooModel

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
QR_READ_FIELDS = ["id", "name", "content", "error_correction", "box_size", "qr_image"]
DEFAULT_ERROR_CORRECTION = "M"
DEFAULT_BOX_SIZE = 10


def run_qr_code_demo(client: OdooClient, output_dir: Path) -> Path:
    """Create a qr.code.item record in Odoo and save its generated PNG locally.

    Parameters:
        client (OdooClient): Authenticated Odoo JSON-2 API client.
        output_dir (Path): Directory where the decoded PNG image will be written.

    Returns:
        Path: Path to the saved PNG file.

    Raises:
        RuntimeError: If Odoo does not return a valid PNG image payload.

    Example:
        png_path = run_qr_code_demo(client, Path("output"))
    """
    print("\n=== 2. QR Code Demo (qr.code.item) ===")

    qr_id = client.create(
        OdooModel.QR_CODE_ITEM,
        {
            "name": "External API QR Code",
            "content": "https://www.odoo.com",
            "error_correction": DEFAULT_ERROR_CORRECTION,
            "box_size": DEFAULT_BOX_SIZE,
        },
    )
    print(f"[CREATE] Created qr.code.item id={qr_id}")

    rows = client.read(OdooModel.QR_CODE_ITEM, [qr_id], QR_READ_FIELDS)
    record = rows[0]
    encoded_image, filename = _extract_image_payload(record.get("qr_image"), qr_id)

    png_bytes = base64.b64decode(encoded_image)
    if not png_bytes.startswith(PNG_SIGNATURE):
        raise RuntimeError("Decoded qr_image payload is not a valid PNG file")

    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / filename
    output_path.write_bytes(png_bytes)

    print(
        f"[READ]   Generated QR for '{record['content']}' "
        f"({len(png_bytes)} bytes, level={record['error_correction']})"
    )
    print(f"[SAVED]  Wrote PNG to {output_path}")
    return output_path


def _extract_image_payload(qr_image: object, qr_id: int) -> tuple[str, str]:
    """Extract (base64_content, filename) from Odoo 20's BinaryValue JSON object.

    Parameters:
        qr_image (object): Value of the qr_image field returned by /json/2 read().
        qr_id (int): Record ID used as fallback filename suffix.

    Returns:
        tuple[str, str]: Base64-encoded PNG data and target filename.

    Raises:
        RuntimeError: If qr_image is missing or does not contain base64 content.

    Example:
        b64, name = _extract_image_payload({"filename": "qr-1.png", "content": "..."}, 1)
    """
    fallback_name = f"qr_{qr_id}.png"
    if isinstance(qr_image, dict):
        content = qr_image.get("content")
        filename = qr_image.get("filename") or fallback_name
        if isinstance(content, str) and content:
            return content, str(filename)
    if isinstance(qr_image, str) and qr_image:
        return qr_image, fallback_name
    raise RuntimeError(f"Expected base64 PNG in qr_image for record id={qr_id}")
