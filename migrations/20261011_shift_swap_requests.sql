-- Additive migration for Shift Swap (Tukar Jaga) Danru Delegation Settings
-- Preserves canonical employee_rosters authority (ADR-004), attendance chain (ADR-005)
-- and existing shift_swap_requests schema (20261003_shift_swap_f6.sql).

CREATE TABLE IF NOT EXISTS shift_swap_site_settings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    site_id INTEGER NOT NULL UNIQUE,
    danru_delegation_enabled INTEGER NOT NULL DEFAULT 1 CHECK(danru_delegation_enabled IN (0, 1)),
    updated_by_user_id INTEGER,
    updated_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE CASCADE,
    FOREIGN KEY (site_id) REFERENCES sites(id) ON DELETE CASCADE,
    FOREIGN KEY (updated_by_user_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_shift_swap_site_settings_tenant
ON shift_swap_site_settings(tenant_id, site_id);
