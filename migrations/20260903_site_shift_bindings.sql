-- Site = Branch = Project = Penempatan for outsource operations.
-- This is an authoring constraint only; employee_rosters remains schedule authority.
CREATE TABLE IF NOT EXISTS site_shift_bindings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    site_id INTEGER NOT NULL,
    shift_id INTEGER NOT NULL,
    is_default INTEGER NOT NULL DEFAULT 0 CHECK(is_default IN (0, 1)),
    is_active INTEGER NOT NULL DEFAULT 1 CHECK(is_active IN (0, 1)),
    created_at TEXT NOT NULL,
    created_by_user_id INTEGER,
    updated_at TEXT,
    updated_by_user_id INTEGER,
    UNIQUE(site_id, shift_id),
    FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
    FOREIGN KEY (site_id) REFERENCES sites(id) ON DELETE RESTRICT,
    FOREIGN KEY (shift_id) REFERENCES shifts(id) ON DELETE RESTRICT,
    FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (updated_by_user_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_site_shift_bindings_scope
ON site_shift_bindings(tenant_id, site_id, is_active, shift_id);

CREATE UNIQUE INDEX IF NOT EXISTS idx_site_shift_bindings_one_default
ON site_shift_bindings(site_id)
WHERE is_default = 1 AND is_active = 1;
