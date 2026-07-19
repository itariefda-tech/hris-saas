"""Canonical Organization domain routes.

The organization blueprint owns the public namespace while delegating to the
existing admin controllers. This keeps one controller/service/data source
during the compatibility window for legacy dashboard routes.
"""

from flask import Blueprint, current_app

from .clients.routes import register_routes as register_client_routes
from .company.routes import register_routes as register_company_routes
from .locations.routes import register_routes as register_location_routes
from .structure.routes import register_routes as register_structure_routes


def organization_bp() -> Blueprint:
    blueprint = Blueprint("organization", __name__, url_prefix="/admin/organization")

    @blueprint.before_request
    def _reuse_admin_guards():
        for guard in current_app.before_request_funcs.get("admin", ()):
            response = current_app.ensure_sync(guard)()
            if response is not None:
                return response
        return None

    register_company_routes(blueprint)
    register_client_routes(blueprint)
    register_location_routes(blueprint)
    register_structure_routes(blueprint)
    return blueprint
