from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EmployeeCore7Summary:
    employee_id: int
    tenant_id: int | None
    employee_number: str
    full_name: str
    work_email: str | None
    primary_phone: str | None
    gender: str | None
    marital_status: str | None
    employment_status: str

    @classmethod
    def from_row(cls, row: dict) -> "EmployeeCore7Summary":
        tenant_id = row.get("tenant_id")
        return cls(
            employee_id=int(row["employee_id"]),
            tenant_id=int(tenant_id) if tenant_id is not None else None,
            employee_number=str(row.get("employee_number") or ""),
            full_name=str(row.get("full_name") or ""),
            work_email=row.get("work_email"),
            primary_phone=row.get("primary_phone"),
            gender=row.get("gender"),
            marital_status=row.get("marital_status"),
            employment_status=str(row.get("employment_status") or "draft"),
        )
