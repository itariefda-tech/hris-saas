ALTER TABLE client_contacts ADD COLUMN user_id INTEGER;

CREATE TABLE IF NOT EXISTS client_user_sites (
    user_id INTEGER NOT NULL,
    client_id INTEGER NOT NULL,
    site_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_id, site_id),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE CASCADE,
    FOREIGN KEY (site_id) REFERENCES sites(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_client_user_sites_client_site
ON client_user_sites(client_id, site_id);

INSERT INTO client_contacts (
    client_id, contact_type, name, email, is_primary, notes, user_id, created_at, updated_at
)
SELECT
    s.client_id,
    'OPERATIONAL',
    COALESCE(NULLIF(MAX(s.pic_name), ''), substr(lower(s.pic_email), 1, instr(lower(s.pic_email), '@') - 1)),
    lower(s.pic_email),
    0,
    'Migrated from legacy Site PIC',
    MAX(u.id),
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP
FROM sites s
LEFT JOIN users u
  ON lower(u.email) = lower(s.pic_email)
 AND u.client_id = s.client_id
 AND u.role = 'client_admin'
WHERE s.client_id IS NOT NULL
  AND COALESCE(s.pic_email, '') <> ''
  AND NOT EXISTS (
      SELECT 1 FROM client_contacts cc
      WHERE cc.client_id = s.client_id AND lower(cc.email) = lower(s.pic_email)
  )
GROUP BY s.client_id, lower(s.pic_email);

UPDATE client_contacts
SET user_id = (
    SELECT u.id
    FROM users u
    WHERE lower(u.email) = lower(client_contacts.email)
      AND u.client_id = client_contacts.client_id
      AND u.role = 'client_admin'
    ORDER BY u.id
    LIMIT 1
)
WHERE user_id IS NULL
  AND COALESCE(email, '') <> '';

INSERT OR IGNORE INTO client_user_sites (
    user_id, client_id, site_id, created_at, updated_at
)
SELECT u.id, u.client_id, u.site_id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
FROM users u
JOIN sites s ON s.id = u.site_id AND s.client_id = u.client_id
WHERE u.role IN ('client_admin', 'client_assistant', 'client_supervisor', 'client_operational')
  AND u.client_id IS NOT NULL
  AND u.site_id IS NOT NULL;

INSERT OR IGNORE INTO client_user_sites (
    user_id, client_id, site_id, created_at, updated_at
)
SELECT u.id, s.client_id, s.id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
FROM sites s
JOIN users u
  ON lower(u.email) = lower(s.pic_email)
 AND u.client_id = s.client_id
 AND u.role = 'client_admin'
WHERE s.client_id IS NOT NULL
  AND COALESCE(s.pic_email, '') <> '';
