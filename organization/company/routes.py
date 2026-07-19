from flask import Blueprint

from .._dispatch import dispatch_admin


def register_routes(blueprint: Blueprint) -> None:
    @blueprint.get("/company")
    def company():
        return dispatch_admin("admin.company_profile_settings")

    @blueprint.post("/company")
    def company_save():
        return dispatch_admin("admin.company_profile_settings_save")

    @blueprint.post("/company/sync-ho-site")
    def company_sync_ho_site():
        return dispatch_admin("admin.company_profile_sync_ho_site")

    @blueprint.post("/company/sync-internal-ho")
    def company_sync_internal_ho():
        return dispatch_admin("admin.company_profile_sync_internal_ho")
