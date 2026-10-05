"""Explicit, backup-gated employee Compensation/Setup upgrade. Rehearsal by default."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from services.payroll_compensation import install_schema as compensation
from services.payroll_setup_configuration import install_schema as configuration


def connect(path, mode):
    return sqlite3.connect(path.resolve().as_uri() + '?mode=' + mode, uri=True, timeout=30)


def healthy(conn):
    if conn.execute('PRAGMA integrity_check').fetchone()[0] != 'ok' or conn.execute('PRAGMA foreign_key_check').fetchall():
        raise RuntimeError('Integrity/FK gate failed')


def snapshot(source, path):
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'wb'):
        pass
    with closing(connect(path, 'rw')) as target:
        source.backup(target)
        healthy(target)


def schema(conn):
    return list(conn.execute('SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type,name'))


def row_digests(conn):
    result = {}
    for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
        quoted = '"' + name.replace('"', '""') + '"'
        rows = [repr(tuple(row)) for row in conn.execute('SELECT * FROM ' + quoted)]
        result[name] = hashlib.sha256('\n'.join(sorted(rows)).encode()).hexdigest()
    return result


def upgrade(conn):
    before = row_digests(conn)
    compensation(conn)
    configuration(conn)
    healthy(conn)
    after = row_digests(conn)
    if any(after.get(name) != digest for name, digest in before.items()):
        raise RuntimeError('Original row data changed; preserve backup and stop')
    return len(before)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True, type=Path)
    parser.add_argument('--backup', required=True, type=Path)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if not args.database.is_file(): parser.error('Select an existing verified database')
    rehearsal = args.backup.with_name(args.backup.name + '.rehearsal')
    if args.backup.exists() or rehearsal.exists(): parser.error('Backup/rehearsal destinations must be new')
    with closing(connect(args.database, 'ro')) as source:
        healthy(source)
        original_schema = schema(source)
        snapshot(source, args.backup)
    with closing(connect(args.backup, 'ro')) as backup: snapshot(backup, rehearsal)
    with closing(connect(rehearsal, 'rw')) as target:
        count = upgrade(target)
        upgrade(target)
    if args.apply:
        with closing(connect(args.database, 'rw')) as target:
            if schema(target) != original_schema: raise RuntimeError('Live schema changed after rehearsal; stop')
            healthy(target)
            upgrade(target)
    print(json.dumps({'applied':args.apply,'backup':str(args.backup),'rehearsal':str(rehearsal),
                      'original_tables_preserved':count,'integrity':'ok','foreign_key_violations':0,
                      'employee_data_imported':False,'tariff_approved':False,'payroll_calculated':False}))


if __name__ == '__main__': main()
