{
    "name": "Event Stream (Kafka-Like)",
    "version": "18.0.1.0.0",
    "summary": "Teaches Kafka-style producer/consumer, transactional outbox, offsets, lag, and replay in Odoo",
    "category": "Tutorial",
    "author": "dreamoutbox",
    "license": "LGPL-3",
    "depends": ["base", "bus"],
    "data": [
        "security/ir.model.access.csv",
        "data/consumer_group_data.xml",
        "data/ir_cron_data.xml",
        "views/event_stream_message_views.xml",
        "views/event_consumer_group_views.xml",
        "views/event_consumer_delivery_views.xml",
        "views/event_stream_menus.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "event_stream_demo/static/src/css/event_stream_list.css",
        ],
    },
    "installable": True,
    "application": True,
}
