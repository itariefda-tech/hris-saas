-- Migration: employee_ptkp_history and spouse_has_income column
-- Supports historical PTKP tracking across payroll periods (e.g. UAT May 2026 to present)

CREATE TABLE IF NOT EXISTS employee_ptkp_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL REFERENCES tenants(id),
    employee_id INTEGER NOT NULL REFERENCES employees(id),
    ptkp_status TEXT NOT NULL,
    nominal REAL,
    marital_status TEXT,
    number_of_dependents INTEGER DEFAULT 0,
    spouse_has_income INTEGER DEFAULT 0,
    effective_month TEXT NOT NULL,
    effective_month_end TEXT,
    reason TEXT,
    created_by_user_id INTEGER REFERENCES users(id),
    created_by_name TEXT,
    created_at TEXT NOT NULL,
    deleted_at TEXT,
    deleted_by INTEGER,
    FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_employee_ptkp_history_emp 
ON employee_ptkp_history(tenant_id, employee_id, effective_month, deleted_at);
