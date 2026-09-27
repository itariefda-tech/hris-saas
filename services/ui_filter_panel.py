"""Reusable backend contract for the Side Filter Panel UI pattern."""

from __future__ import annotations

from collections.abc import Iterable, Mapping


SIDE_FILTER_PANEL_V1 = "ui.side-filter-panel.v1"


def build_side_filter_panel_context(
    *,
    title: str,
    values: Mapping[str, object],
    filter_keys: Iterable[str],
    route_name: str = SIDE_FILTER_PANEL_V1,
) -> dict[str, object]:
    """Return the presentation-only context shared by Side Filter Panel callers.

    The caller retains ownership of filter parsing, authorization, query execution,
    and option loading. This wrapper only standardizes the UI identity and selected
    filter state, so it cannot become a parallel domain/query owner.
    """

    normalized_keys = tuple(dict.fromkeys(str(key).strip() for key in filter_keys if str(key).strip()))
    if not title.strip():
        raise ValueError("Side Filter Panel title is required.")
    if not route_name.startswith("ui.side-filter-panel.v1"):
        raise ValueError("Unsupported Side Filter Panel route name.")

    active_filter_keys = tuple(
        key for key in normalized_keys if str(values.get(key) or "").strip()
    )
    return {
        "route_name": route_name,
        "title": title.strip(),
        "filter_keys": normalized_keys,
        "active_filter_keys": active_filter_keys,
        "active_filter_count": len(active_filter_keys),
    }
