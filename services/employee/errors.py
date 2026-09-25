from __future__ import annotations


class EmployeeServiceError(Exception):
    status_code = 400
    code = "employee_service_error"

    def __init__(self, message: str, *, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}

    def to_dict(self) -> dict:
        return {
            "ok": False,
            "code": self.code,
            "message": self.message,
            "details": self.details,
        }


class EmployeeValidationError(EmployeeServiceError):
    status_code = 422
    code = "employee_validation_error"


class EmployeeServiceForbidden(EmployeeServiceError):
    status_code = 403
    code = "employee_forbidden"


class EmployeeServiceNotFound(EmployeeServiceError):
    status_code = 404
    code = "employee_not_found"


class EmployeeCreateConflict(EmployeeServiceError):
    status_code = 409
    code = "employee_create_conflict"


class EmployeeImportBufferConflict(EmployeeServiceError):
    status_code = 409
    code = "employee_import_buffer_conflict"


class EmployeeReadinessConflict(EmployeeServiceError):
    status_code = 409
    code = "employee_readiness_conflict"


class EmployeeBulkConflict(EmployeeServiceError):
    status_code = 409
    code = "employee_bulk_conflict"


class EmployeeBulkRequestError(EmployeeServiceError):
    status_code = 400
    code = "employee_bulk_request_invalid"


class EmployeeBulkLimitError(EmployeeServiceError):
    status_code = 413
    code = "employee_bulk_limit_exceeded"


class EmployeeCreateInvariantError(EmployeeServiceError):
    status_code = 500
    code = "employee_create_invariant_error"
