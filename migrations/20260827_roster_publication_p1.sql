PRAGMA foreign_keys = ON;

ALTER TABLE attendance_events ADD COLUMN roster_publication_key TEXT;
CREATE INDEX IF NOT EXISTS idx_attendance_events_publication
ON attendance_events(roster_publication_key, work_date);
