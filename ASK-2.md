# Where Does Odoo Save Uploaded Files?

By default, Odoo splits every uploaded file into **two places**: the raw file bytes on disk (**filestore**) and the metadata in **PostgreSQL**.

## 1. Raw File Bytes: The Filestore (Filesystem)

Odoo stores the actual file content on disk inside the configured `data_dir`:

```text
<data_dir>/filestore/<database_name>/<first-2-chars-of-sha1>/<sha1-hash>
```

In this project:

- `config/odoo.conf` sets `data_dir = /var/lib/odoo`.
- `docker-compose.yml` persists `/var/lib/odoo` in the named Docker volume `odoo-web-data`.
- For the `odoo_dev` database, uploaded files live inside the `odoo` container at:
  `/var/lib/odoo/filestore/odoo_dev/<xx>/<sha1>`

Because files are named by their **SHA-1 hash**, uploading the exact same file twice only stores one copy on disk (automatic deduplication).

Inspect the filestore inside the container:

```bash
docker compose exec odoo find /var/lib/odoo/filestore/odoo_dev -maxdepth 2 -type f | head -n 20
```

## 2. File Metadata: PostgreSQL (`ir_attachment` table)

Both `fields.Binary(attachment=True)` (single-file upload) and `fields.Many2many("ir.attachment")` (multi-file upload) create a row in PostgreSQL's `ir_attachment` table containing:

- `name` (original filename, e.g. `report.pdf`)
- `mimetype` (e.g. `application/pdf`)
- `file_size` (bytes)
- `res_model`, `res_id`, `res_field` (which record and field own the file)
- `store_fname` (relative path in the filestore, e.g. `a1/a1b2c3...`)

Inspect attachment metadata in PostgreSQL:

```bash
docker compose exec db psql -U odoo -d odoo_dev -c "SELECT id, name, res_model, file_size, store_fname FROM ir_attachment WHERE res_model = 'file.upload.item' OR res_model IS NULL ORDER BY id DESC LIMIT 10;"
```

## 3. When Are Files Stored Inside PostgreSQL Instead?

Odoo only stores raw bytes inside PostgreSQL (`bytea` column) if:

- A model explicitly defines `fields.Binary(attachment=False)` (stored directly in the model's table column), or
- The system parameter `ir_attachment.location` is changed from `file` (default) to `db` (stored in `ir_attachment.db_datas`).

Keeping the default filestore storage (`attachment=True`) is recommended so PostgreSQL stays small and backups remain fast. Remember to back up **both** volumes (`odoo-db-data` and `odoo-web-data`) in production.
