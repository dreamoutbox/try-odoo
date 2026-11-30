"""Helper piped into `odoo shell` by start.sh to mint a 1-day dev RPC API key."""

from datetime import datetime, timedelta

KEY_PREFIX = "GENERATED_ODOO_API_KEY="
KEY_TTL_DAYS = 1

admin = env.ref("base.user_admin")  # noqa: F821 (provided by odoo shell)
api_key = env["res.users.apikeys"].with_user(admin)._generate(  # noqa: F821
    scope="rpc",
    name="external-api-demo",
    expiration_date=datetime.now() + timedelta(days=KEY_TTL_DAYS),
)
env.cr.commit()  # noqa: F821
print(f"{KEY_PREFIX}{api_key}")
