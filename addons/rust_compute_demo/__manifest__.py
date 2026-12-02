{
    "name": "Rust FFI Compute",
    "version": "18.0.1.0.0",
    "summary": "Calls a compiled Rust shared library from Odoo 18 via ctypes FFI",
    "category": "Tools",
    "author": "dreamoutbox",
    "license": "LGPL-3",
    "depends": ["base"],
    "data": [
        "security/ir.model.access.csv",
        "views/rust_compute_job_views.xml",
        "views/rust_compute_menus.xml",
    ],
    "installable": True,
    "application": True,
}
