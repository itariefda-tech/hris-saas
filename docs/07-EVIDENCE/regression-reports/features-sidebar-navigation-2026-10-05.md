# Features sidebar navigation — 2026-10-05

Scope: application shell navigation only. Bulk Operations, Calendar, and Reports are
children of Features in that order. Existing routes, permissions, role restrictions,
menu visibility, domain services, and data contracts are preserved.

The default destination is the first accessible child. Opening from another group
navigates there; closing an active Features group hides its children without navigation.
Reopening the active group preserves the current page. Direct loads/reloads expand the
active group. Expanded desktop shows labels; collapsed desktop/mobile show child icons.

Verification uses synthetic shell rendering and isolated disposable Flask/SQLite fixtures:

- Sidebar/browser/layout: 34 cases covering five themes, keyboard, reload, duplicate
  initialization, denied storage, role/permission gates, and desktop/mobile geometry.
- Bulk matrix API/browser regression: 8 cases; initial run 7 passed, 1 failed because
  an old selector counted the default parent link together with the Bulk child.
  The selector now targets the Features submenu and preserves navigation assertions.
  The failed case rerun passed.
- Mobile screenshot inspection found submenu labels visible due to CSS specificity.
  A Features-scoped mobile rule hides those labels; a regression assertion was added.
  The mobile/filter browser case rerun passed, and its final screenshot was inspected.
- git diff --check passed.

No operational database, production mutation, deployment, or external release was used.
Manual operator acceptance in the target browser remains the next checkpoint.
