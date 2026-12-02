{
    "name": "QR Code Generator",
    "version": "18.0.1.0.0",
    "summary": "Standalone app demonstrating external Python package usage with qrcode",
    "category": "Tools",
    "author": "dreamoutbox",
    "license": "LGPL-3",
    "depends": ["base"],
    "external_dependencies": {
        "python": ["qrcode"],
    },
    "data": [
        "security/ir.model.access.csv",
        "views/qr_code_item_views.xml",
        "views/qr_code_menus.xml",
    ],
    "installable": True,
    "application": True,
}
