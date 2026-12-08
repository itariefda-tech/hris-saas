from flask import Blueprint

from .._dispatch import dispatch_admin


def register_routes(blueprint: Blueprint) -> None:
    @blueprint.get("/clients")
    def clients():
        return dispatch_admin("admin.clients")

    @blueprint.post("/clients/create")
    def clients_create():
        return dispatch_admin("admin.clients_create")

    @blueprint.get("/clients/<int:client_id>")
    def client_profile(client_id: int):
        return dispatch_admin("admin.client_profile", client_id=client_id)

    @blueprint.post("/clients/<int:client_id>/update")
    def clients_update(client_id: int):
        return dispatch_admin("admin.clients_update", client_id=client_id)

    @blueprint.post("/clients/<int:client_id>/delete")
    def clients_delete(client_id: int):
        return dispatch_admin("admin.clients_delete", client_id=client_id)

    @blueprint.post("/clients/<int:client_id>/contract/save")
    def client_contract_save(client_id: int):
        return dispatch_admin("admin.client_contract_save", client_id=client_id)

    @blueprint.post("/clients/<int:client_id>/billing/save")
    def client_billing_save(client_id: int):
        return dispatch_admin("admin.client_billing_save", client_id=client_id)

    @blueprint.post("/clients/<int:client_id>/dashboard-policy/save")
    def client_dashboard_policy_save(client_id: int):
        return dispatch_admin("admin.client_dashboard_policy_save", client_id=client_id)

    @blueprint.post("/clients/<int:client_id>/contacts/create")
    def client_contacts_create(client_id: int):
        return dispatch_admin("admin.client_contacts_create", client_id=client_id)

    @blueprint.post("/clients/contacts/<int:contact_id>/primary")
    def client_contacts_primary(contact_id: int):
        return dispatch_admin("admin.client_contacts_primary", contact_id=contact_id)

    @blueprint.post("/clients/contacts/<int:contact_id>/sites")
    def client_contacts_sites(contact_id: int):
        return dispatch_admin("admin.client_contacts_sites", contact_id=contact_id)

    @blueprint.post("/clients/contacts/<int:contact_id>/reset-password")
    def client_contacts_reset_password(contact_id: int):
        return dispatch_admin("admin.client_contacts_reset_password", contact_id=contact_id)

    @blueprint.post("/clients/contacts/<int:contact_id>/delete")
    def client_contacts_delete(contact_id: int):
        return dispatch_admin("admin.client_contacts_delete", contact_id=contact_id)
