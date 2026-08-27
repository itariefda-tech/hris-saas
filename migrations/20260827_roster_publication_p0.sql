PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS roster_publications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    publication_key TEXT NOT NULL UNIQUE,
    tenant_id INTEGER NOT NULL,
    client_id INTEGER,
    site_id INTEGER,
    employee_user_id INTEGER,
    date_from TEXT NOT NULL,
    date_to TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PUBLISHED',
    employee_count INTEGER NOT NULL DEFAULT 0,
    roster_count INTEGER NOT NULL DEFAULT 0,
    workday_count INTEGER NOT NULL DEFAULT 0,
    offday_count INTEGER NOT NULL DEFAULT 0,
    locked_count INTEGER NOT NULL DEFAULT 0,
    approved_count INTEGER NOT NULL DEFAULT 0,
    source_checksum TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    published_by_user_id INTEGER,
    published_at TEXT NOT NULL,
    superseded_at TEXT,
    superseded_by_publication_id INTEGER,
    created_at TEXT NOT NULL,
    FOREIGN KEY (published_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (superseded_by_publication_id) REFERENCES roster_publications(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS roster_publication_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    publication_id INTEGER NOT NULL,
    roster_id INTEGER NOT NULL,
    employee_id INTEGER NOT NULL,
    roster_date TEXT NOT NULL,
    shift_id INTEGER,
    work_mode_policy_version_id INTEGER,
    roster_updated_at TEXT,
    roster_checksum TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(publication_id, roster_id),
    FOREIGN KEY (publication_id) REFERENCES roster_publications(id) ON DELETE RESTRICT,
    FOREIGN KEY (roster_id) REFERENCES employee_rosters(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_roster_publications_scope_period
ON roster_publications(tenant_id, site_id, date_from, date_to, status);
CREATE INDEX IF NOT EXISTS idx_roster_publication_items_roster
ON roster_publication_items(roster_id, publication_id);
