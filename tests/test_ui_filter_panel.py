from services.ui_filter_panel import SIDE_FILTER_PANEL_V1, build_side_filter_panel_context


def test_side_filter_panel_context_tracks_only_declared_selected_filters():
    panel = build_side_filter_panel_context(
        title="Employee",
        values={"status": "active", "site_id": "", "unrelated": "kept-out"},
        filter_keys=("status", "site_id", "status"),
        route_name=f"{SIDE_FILTER_PANEL_V1}.employee-directory",
    )

    assert panel["route_name"] == "ui.side-filter-panel.v1.employee-directory"
    assert panel["filter_keys"] == ("status", "site_id")
    assert panel["active_filter_keys"] == ("status",)
    assert panel["active_filter_count"] == 1
