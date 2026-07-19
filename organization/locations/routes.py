from flask import Blueprint

from .._dispatch import dispatch_admin


def register_routes(blueprint: Blueprint) -> None:
    @blueprint.get("/locations")
    def locations():
        return dispatch_admin("admin.sites")

    @blueprint.post("/locations/create")
    def locations_create():
        return dispatch_admin("admin.settings_sites_create")

    @blueprint.post("/locations/<int:site_id>/update")
    def locations_update(site_id: int):
        return dispatch_admin("admin.settings_sites_update", site_id=site_id)

    @blueprint.post("/locations/<int:site_id>/toggle")
    def locations_toggle(site_id: int):
        return dispatch_admin("admin.settings_sites_toggle", site_id=site_id)

    @blueprint.post("/locations/<int:site_id>/delete")
    def locations_delete(site_id: int):
        return dispatch_admin("admin.settings_sites_delete", site_id=site_id)
