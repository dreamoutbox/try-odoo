{
    "name": "File Upload Demo",
    "version": "20.0.1.0.0",
    "summary": "Demonstrates single and multi-file uploads with validation in Odoo 20",
    "category": "Tools",
    "author": "dreamoutbox",
    "license": "LGPL-3",
    "depends": ["base"],
    "data": [
        "security/ir.access.csv",
        "views/file_upload_item_views.xml",
        "views/file_upload_menus.xml",
    ],
    "installable": True,
    "application": True,
}
