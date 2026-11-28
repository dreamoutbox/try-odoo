# Postmortem: Todo Dashboard Missing from Odoo App Switcher

**Date:** 2026-11-28
**Severity:** Low
**Status:** Resolved

## Summary
After refactoring `addons/todo_dashboard` from a concrete snapshot model (`todo.summary`) to a stateless `AbstractModel` (`todo.dashboard.service`), the **Todo Dashboard** menu disappeared from the Odoo app switcher even though the module installed and its unit tests passed. Changing the server actions' `model_id` to `todo_app.model_todo_task` restored menu visibility.

## Impact
Local development environment only (`odoo_dev`). **Todo Dashboard** was inaccessible from the UI app switcher for ~3 minutes.

## Timeline
- `17:31` — Refactored `addons/todo_dashboard` to remove `todo.summary` and `security/ir.access.csv`, replacing menu actions with `ir.actions.server` pointing at `model_todo_dashboard_service`.
- `17:32` — Upgraded `todo_dashboard`; existing unit tests passed without checking UI menu visibility.
- `17:34` — User reported **Todo Dashboard** was missing from the app switcher even after restarting Docker Compose.
- `17:35` — Updated `model_id` on all three server actions to `todo_app.model_todo_task`, added a menu-visibility regression test, upgraded the module, and confirmed all 3 tests passed.

## Root Cause
Odoo's `ir.ui.menu._filter_visible_menus()` hides any menu item whose linked action references a `model_id` that the current user lacks read access to, and hides any parent menu whose children are all hidden. Because `todo.dashboard.service` is an `AbstractModel` with no `ir.access` rule, all three child menus under `menu_todo_dashboard_root` were filtered out, causing the root app menu to disappear for non-superuser sessions (including `base.user_admin`).

## Detection
User visual inspection of the Odoo app switcher after restarting Docker Compose. Unit tests missed it because they only exercised Python methods on `todo.dashboard.service` and never queried `ir.ui.menu._visible_menu_ids()`.

## Resolution
- Pointed `model_id` on `action_todo_dashboard_all`, `action_todo_dashboard_open`, and `action_todo_dashboard_high_priority` in `addons/todo_dashboard/views/todo_dashboard_views.xml` to `todo_app.model_todo_task` (which `base.group_user` already has `crud` access to via `addons/todo_app/security/ir.access.csv`).
- Added `test_dashboard_menu_visible_to_internal_user` in `addons/todo_dashboard/tests/test_todo_dashboard_service.py` to assert `menu_todo_dashboard_root` is present in `ir.ui.menu._visible_menu_ids()` for `base.user_admin`.

## Lessons Learned / Action Items
- [x] Add regression test asserting root menu visibility via `ir.ui.menu.with_user(...)._visible_menu_ids()` in `addons/todo_dashboard/tests/test_todo_dashboard_service.py`.
- [ ] For future standalone addons using `ir.actions.server` on menus, always target a model with an explicit `ir.access` rule (e.g., the source data model) rather than an unprotected `AbstractModel`.
- [ ] Include a menu-visibility assertion whenever adding or changing top-level app menus or removing `ir.access.csv`.
