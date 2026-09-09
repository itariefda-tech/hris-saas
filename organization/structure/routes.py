from flask import Blueprint, request

from .._dispatch import dispatch_admin


def register_routes(blueprint: Blueprint) -> None:
    @blueprint.get("/structure")
    def structure():
        return dispatch_admin("admin.organization_structure_page")

    @blueprint.get("/structure/units")
    def structure_units():
        return dispatch_admin("admin.organization_structure_units")

    @blueprint.post("/structure/units")
    def structure_units_create():
        return dispatch_admin("admin.organization_structure_units_create")

    @blueprint.route("/structure/units/<int:unit_id>", methods=["PATCH", "POST"])
    def structure_unit_update(unit_id: int):
        endpoint = (
            "admin.organization_structure_unit_patch"
            if request.method == "PATCH"
            else "admin.organization_structure_unit_update"
        )
        return dispatch_admin(endpoint, unit_id=unit_id)

    @blueprint.post("/structure/units/<int:unit_id>/status")
    def structure_unit_status(unit_id: int):
        return dispatch_admin("admin.organization_structure_unit_status", unit_id=unit_id)

    @blueprint.get("/structure/units/tree")
    def structure_units_tree():
        return dispatch_admin("admin.organization_structure_units_tree")

    @blueprint.get("/structure/levels")
    def structure_levels():
        return dispatch_admin("admin.organization_structure_levels")

    @blueprint.post("/structure/levels")
    def structure_levels_create():
        return dispatch_admin("admin.organization_structure_levels_create")

    @blueprint.patch("/structure/levels/<int:level_id>")
    def structure_level_update(level_id: int):
        return dispatch_admin("admin.organization_structure_level_update", level_id=level_id)

    @blueprint.post("/structure/levels/<int:level_id>/status")
    def structure_level_status(level_id: int):
        return dispatch_admin("admin.organization_structure_level_status", level_id=level_id)

    @blueprint.get("/structure/grades")
    def structure_grades():
        return dispatch_admin("admin.organization_structure_grades")

    @blueprint.post("/structure/grades")
    def structure_grades_create():
        return dispatch_admin("admin.organization_structure_grades_create")

    @blueprint.patch("/structure/grades/<int:grade_id>")
    def structure_grade_update(grade_id: int):
        return dispatch_admin("admin.organization_structure_grade_update", grade_id=grade_id)

    @blueprint.post("/structure/grades/<int:grade_id>/status")
    def structure_grade_status(grade_id: int):
        return dispatch_admin("admin.organization_structure_grade_status", grade_id=grade_id)

    @blueprint.get("/structure/certificates")
    def structure_certificates():
        return dispatch_admin("admin.organization_structure_certificates")

    @blueprint.post("/structure/certificates")
    def structure_certificates_create():
        return dispatch_admin("admin.organization_structure_certificates_create")

    @blueprint.patch("/structure/certificates/<int:certificate_type_id>")
    def structure_certificate_update(certificate_type_id: int):
        return dispatch_admin(
            "admin.organization_structure_certificate_update",
            certificate_type_id=certificate_type_id,
        )

    @blueprint.post("/structure/certificates/<int:certificate_type_id>/status")
    def structure_certificate_status(certificate_type_id: int):
        return dispatch_admin(
            "admin.organization_structure_certificate_status",
            certificate_type_id=certificate_type_id,
        )

    @blueprint.get("/structure/positions")
    def structure_positions():
        return dispatch_admin("admin.organization_structure_positions")

    @blueprint.post("/structure/positions")
    def structure_positions_create():
        return dispatch_admin("admin.organization_structure_positions_create")

    @blueprint.patch("/structure/positions/<int:position_id>")
    def structure_position_update(position_id: int):
        return dispatch_admin("admin.organization_structure_position_update", position_id=position_id)

    @blueprint.post("/structure/positions/<int:position_id>/status")
    def structure_position_status(position_id: int):
        return dispatch_admin("admin.organization_structure_position_status", position_id=position_id)

    @blueprint.delete("/structure/positions/<int:position_id>")
    def structure_position_delete(position_id: int):
        return dispatch_admin("admin.organization_structure_position_delete", position_id=position_id)

    @blueprint.get("/structure/chart")
    def structure_chart():
        return dispatch_admin("admin.organization_structure_chart")
