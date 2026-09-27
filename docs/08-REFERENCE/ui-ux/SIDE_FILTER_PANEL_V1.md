---
title: Side Filter Panel v1
document_type: reference
status: ACTIVE
module: ui-ux
owner: platform
last_verified: 2026-09-27
code_references:
  - services/ui_filter_panel.py
  - templates/dashboard/admin_employees.html
  - templates/dashboard/admin_bulk_operations.html
  - templates/dashboard/partials/side_filter_panel_header.html
  - static/css/bulk_operations_workspace.css
  - static/js/bulk_operations_workspace.js
---

# Side Filter Panel v1

## Instruction route

Use the identifier **`ui.side-filter-panel.v1`** when requesting this filter style.
For an Employee Directory-specific request, use
**`ui.side-filter-panel.v1.employee-directory`**. Bulk Operations uses
**`ui.side-filter-panel.v1.bulk-operations`**. These are UI-contract identifiers,
not HTTP endpoints; the owning module retains its existing page/API route.

## Standard behavior

- Desktop panel opens to the left of its filter trigger and is top-aligned to it.
- Mobile panel opens below the trigger to remain inside the viewport.
- The panel is single-column, compact, vertically scrollable, and has one shared card
  surface rather than one card per field.
- Page scrolling repositions the panel without changing its height or field spacing.
  Recalculate the available height on opening or viewport resize; overflow scrolls
  inside the panel body.
- Header contains the module title, icon-only Reset, `Apply`, and Close.
- Reset is local: it restores visible controls and clears selected marks without
  closing or reloading the panel. `Apply` is the only action that submits filters.

## Backend wrapper

Call `services.ui_filter_panel.build_side_filter_panel_context()` from the page owner:

```python
panel = build_side_filter_panel_context(
    title="Employee",
    values=filters,
    filter_keys=("status", "site_id"),
    route_name="ui.side-filter-panel.v1.employee-directory",
)
```

Pass the returned context as `side_filter_panel`. The wrapper standardizes the UI
route, title, active filter keys, and active count only. It must not parse business
filters, query data, bypass permissions, or own domain-specific option lists.

Use `dashboard/partials/side_filter_panel_header.html` inside the module-owned
filter form to reuse the standard title, Reset, Apply, Close, and active-count header.

Bulk Operations keeps search outside the panel, beside an icon-only filter trigger.
Search submits the applied scope without submitting pending panel edits. Reset clears
panel fields and inherited filters locally, while preserving search and staged Employee
edits; Apply retains the existing unsaved-edit confirmation. Applied scope chips outside
the panel remain immediate removal actions. The badge excludes search and default
ordering (`name`, `asc`).

## Adoption rule

Use this pattern for a compact list/directory filter with staged Apply behavior. Keep
the module's canonical route, service, validation, permission, tenant scope, and query
contract unchanged. Do not use it for multi-step workflows or filters that must apply
immediately on every control change.
