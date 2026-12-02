# Full-Screen App Icon Grid in Odoo 18 Community (`web_responsive`)

## Why Odoo Community Does Not Show an App Icon Grid

The full-screen app icon grid is **Odoo Enterprise's Home Menu** (`web_enterprise`). The official `odoo:18` Docker image runs **Odoo Community Edition**, which instead:

- Redirects `/` directly to the user's **Home Action** (or first app by menu sequence, such as `/odoo/discuss` once `mail` is installed).
- Uses a compact dropdown under the top-left **9-dots app switcher** instead of a full-screen icon grid.

## Solution: OCA `web_responsive`

[OCA/web `web_responsive`](https://github.com/OCA/web/tree/18.0/web_responsive) (v`18.0.1.0.11`, LGPL-3) is the standard open-source Community addon that adds an Enterprise-style responsive UI to Odoo Community:

- **Full-screen App Drawer (icon grid)** with instant keyboard search (Fuse fuzzy search) when clicking the top-left 9-dots icon.
- **Sticky list headers** and responsive form/chatter layout for desktop and mobile.
- **User Preferences** for app menu behavior (`Settings -> Users & Companies -> Users -> Preferences` or top-right avatar -> **My Profile**).
- Only depends on built-in modules (`web`, `web_tour`, `mail`) — no extra Python packages required.

## Step-by-Step Setup

### 1. Run the Install Script

```bash
./tutorials/002-App_grid_web_responsive/install_web_responsive.sh
```

What the script does:
1. Performs a shallow sparse clone of only `web_responsive/` from `https://github.com/OCA/web.git` (branch `18.0`).
2. Copies it into `addons/web_responsive/` (mounted into the container at `/mnt/extra-addons/web_responsive`).
3. Runs `odoo -d odoo_dev -i web_responsive --http-port=8070 --stop-after-init`.
4. Restarts the `odoo` container.

### 2. Use the App Icon Grid

1. Open `http://localhost:8069` and hard-refresh (`Ctrl+Shift+R`) so browser assets reload.
2. Click the **top-left 9-dots app switcher** icon to open the full-screen App Icon Grid.
3. Start typing anywhere in the grid to fuzzy-search apps and menus, then press `Enter` to jump directly.

### 3. Optional: Change Your Default Landing App on `/`

In Odoo 18, you can set a user's **Home Action** (`action_id`) directly, or adjust menu `Sequence`:

1. Open **Settings -> Users & Companies -> Users**, select your user, open the **Preferences** tab, and set **Home Action** (or leave it empty to use the lowest-sequence top-level menu).
2. Alternatively, enable Developer Mode (**Settings -> General Settings -> Activate the developer mode**), open **Settings -> Technical -> User Interface -> Menu Items**, and give your preferred app a lower **Sequence** than **Discuss** (for example `0`).

## Notes

- Because `addons/web_responsive/` is a third-party OCA module downloaded by the script, add `addons/web_responsive/` to `.gitignore` if you do not want to commit vendor code to your repository.
- To update `web_responsive` later, re-run `./tutorials/002-App_grid_web_responsive/install_web_responsive.sh`.
