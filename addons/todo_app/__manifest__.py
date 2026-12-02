{
    "name": "Todo App",
    "version": "18.0.1.0.0",
    "summary": "Basic task manager demonstrating Odoo 18 module development",
    "category": "Productivity",
    "author": "dreamoutbox",
    "license": "LGPL-3",
    "depends": ["base"],
    "data": [
        "security/ir.model.access.csv",
        "views/todo_task_views.xml",
        "views/todo_menus.xml",
    ],
    "installable": True,
    "application": True,
}
