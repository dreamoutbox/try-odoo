{
    "name": "AI Chat Demo",
    "version": "18.0.1.0.0",
    "summary": "ChatGPT-style AI web chat backed by OpenRouter",
    "category": "Tools",
    "author": "dreamoutbox",
    "license": "LGPL-3",
    "depends": ["base", "web"],
    "data": [
        "security/ir.model.access.csv",
        "security/ai_chat_rules.xml",
        "data/ir_config_parameter_data.xml",
        "views/res_config_settings_views.xml",
        "views/ai_chat_actions.xml",
        "views/ai_chat_menus.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "ai_chat_demo/static/src/scss/ai_chat.scss",
            "ai_chat_demo/static/src/js/ai_chat_app.js",
            "ai_chat_demo/static/src/xml/ai_chat_app.xml",
            "ai_chat_demo/static/src/js/allowed_models_field.js",
            "ai_chat_demo/static/src/xml/allowed_models_field.xml",
        ],
    },
    "installable": True,
    "application": True,
}
