{
    "name": "Todo Dashboard",
    "version": "20.0.1.0.0",
    "summary": "Standalone app that queries and summarizes tasks from todo_app",
    "category": "Productivity",
    "author": "Try Odoo",
    "license": "LGPL-3",
    "depends": ["todo_app"],
    "data": [
        "security/ir.access.csv",
        "views/todo_summary_views.xml",
        "views/todo_dashboard_menus.xml",
    ],
    "installable": True,
    "application": True,
}
