{
    "name": "Cron Job Demo",
    "version": "18.0.1.0.0",
    "summary": "Teaches Odoo scheduled actions (ir.cron) with live heartbeat and cleanup jobs",
    "category": "Tools",
    "author": "dreamoutbox",
    "license": "LGPL-3",
    "depends": ["base"],
    "data": [
        "security/ir.model.access.csv",
        "data/ir_cron_data.xml",
        "views/cron_job_log_views.xml",
        "views/cron_job_menus.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "cron_job_demo/static/src/css/cron_job_log_list.css",
        ],
    },
    "installable": True,
    "application": True,
}
