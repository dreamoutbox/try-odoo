# Why `base64` Is Used in `file_upload_demo`

## 1. Why Odoo 18 `fields.Binary` Uses Base64

Odoo's web client and RPC endpoints communicate over JSON, which is text-based and cannot carry arbitrary raw binary bytes (such as PNGs, PDFs, or ZIP archives).

To transfer files safely between the browser, RPC clients, and the Python ORM, Odoo 18 represents `fields.Binary` values as **base64-encoded ASCII `bytes`** (or `False` when empty):

- When you upload a file in the UI, the browser `binary` widget base64-encodes the file before sending it in `web_save` / `create` / `write`.
- Because `file_data = fields.Binary(attachment=True)` is set in `addons/file_upload_demo/models/file_upload_item.py`, Odoo decodes and stores the actual file on disk in the filestore via `ir.attachment`, while still exposing `record.file_data` as base64 `bytes` in Python.

## 2. What `base64` Is Used For in This Addon

1. **Calculating exact file size & enforcing the 5 MB limit (`base64.b64decode`)**:
   - In `addons/file_upload_demo/models/file_upload_item.py`, `decoded_byte_size()` calls `len(base64.b64decode(encoded_data))`.
   - Base64 encoding inflates data size by ~33% (4 ASCII characters per 3 raw bytes). Checking `len(record.file_data)` directly would measure the inflated base64 text rather than the real file size.
   - Decoding recovers the exact raw byte count so `file_size`, `file_size_display`, and the `5 MB` (`MAX_FILE_SIZE_BYTES`) limit in `_check_file_upload()` are accurate.

2. **Simulating browser uploads in unit tests (`base64.b64encode`)**:
   - In `addons/file_upload_demo/tests/test_file_upload_item.py`, tests pass `base64.b64encode(...)` to `file_data` on `create()` and `web_save()` to match the base64 payload format sent by Odoo's web client.

## 3. Why `_primary_file_size()` Uses `with_context(bin_size=False)`

When the web UI saves or reads a form (`web_save()` / `web_read()`), Odoo sets `bin_size=True` in the context so it can send a lightweight size label (like `b"1.23 Kb"`) to the browser instead of streaming the entire base64 file over HTTP.

If `_compute_file_metadata()` or `_check_file_upload()` reads `record.file_data` while `bin_size=True`, `record.file_data` contains that human-readable size label instead of valid base64, causing `base64.b64decode()` to fail with `binascii.Error: Incorrect padding`.

Calling `self.with_context(bin_size=False).file_data` inside `_primary_file_size()` guarantees that Odoo fetches the actual base64 payload whenever computing or validating the byte size.

## 4. Why Multi-File Uploads (`attachment_ids`) Do Not Need `base64`

The multi-file field `attachment_ids = fields.Many2many("ir.attachment", ...)` links directly to `ir.attachment` records, which already store and expose `file_size` in raw bytes (`record.attachment_ids.mapped("file_size")`), so no base64 decoding is needed for them.

*(Note: Newer Odoo 20 versions replaced raw base64 `fields.Binary` values with `BinaryValue`/`BinaryBytes` objects exposing `.size`, whereas Odoo 18 uses base64 `bytes`.)*
