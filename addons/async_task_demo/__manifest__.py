{
    "name": "Async Task Demo",
    "version": "18.0.1.0.0",
    "summary": "Teaches non-blocking background tasks with ir.cron._trigger() and live bus notifications",
    "category": "Tools",
    "author": "dreamoutbox",
    "license": "LGPL-3",
    "depends": ["base", "bus"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron_data.xml",
        "views/async_task_views.xml",
        "views/async_task_menus.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "async_task_demo/static/src/css/async_task_list.css",
        ],
    },
    "installable": True,
    "application": True,
}
