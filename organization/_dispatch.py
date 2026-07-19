"""Dispatch canonical Organization routes to the single legacy controller."""

from flask import abort, current_app


def dispatch_admin(endpoint: str, **values):
    view = current_app.view_functions.get(endpoint)
    if view is None:
        abort(500, description=f"Organization controller is unavailable: {endpoint}")
    return current_app.ensure_sync(view)(**values)
