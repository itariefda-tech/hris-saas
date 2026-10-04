"""Destination Site resolution uses disposable databases with different IDs."""
import json
import sqlite3

import pytest

from scripts.payroll import import_pmr_setup as importer
from services.payroll_setup import COMPONENTS, SOURCE_PROJECT, VERSION, load_source, resolve_setup_site


def destination(path):
    conn = sqlite3.connect(path)
    conn.execute('CREATE TABLE sites (id INTEGER PRIMARY KEY, tenant_id INTEGER, name TEXT)')
    conn.executemany('INSERT INTO sites VALUES (?, ?, ?)', [
        (47, 9, SOURCE_PROJECT), (7, 9, 'Other Project'), (90, 10, SOURCE_PROJECT)])
    conn.commit()
    return conn


def test_destination_name_resolves_its_own_id_and_stays_tenant_scoped(tmp_path):
    conn = destination(tmp_path / 'destination.db')
    try:
        assert resolve_setup_site(conn, tenant_id=9) == 47
        assert resolve_setup_site(conn, tenant_id=10) == 90
        for tenant_id, site_id in [(9, 7), (9, 90), (11, None)]:
            with pytest.raises(ValueError, match='tidak ditemukan'):
                resolve_setup_site(conn, tenant_id=tenant_id, site_id=site_id)
        conn.execute('INSERT INTO sites VALUES (48, 9, ?)', (' pt.  prima makmur bitung ',))
        with pytest.raises(ValueError, match='ganda'):
            resolve_setup_site(conn, tenant_id=9)
        assert resolve_setup_site(conn, tenant_id=9, site_id=47) == 47
    finally:
        conn.close()


def test_importer_uses_destination_id_without_mutating_database(tmp_path, monkeypatch):
    database = tmp_path / 'destination.db'
    destination(database).close()
    before = database.read_bytes()
    monkeypatch.setattr(importer, 'extract_workbook', lambda path, **scope:
                        dict(scope, source_project=SOURCE_PROJECT, rates=[]))
    output = tmp_path / 'private'
    importer.main(['fixture.xlsx', '--tenant-id', '9', '--database', str(database), '--output-dir', str(output)])
    assert json.loads((output / '9' / '47.json').read_text())['site_id'] == 47
    assert not (output / '9' / '7.json').exists()
    assert database.read_bytes() == before
    with pytest.raises(SystemExit):
        importer.main(['fixture.xlsx', '--tenant-id', '9', '--database', str(database),
                       '--site-id', '7', '--output-dir', str(output)])
    with pytest.raises(SystemExit):
        importer.main(['fixture.xlsx', '--tenant-id', '9', '--database', str(tmp_path / 'absent.db')])
    assert not (tmp_path / 'absent.db').exists()


@pytest.mark.parametrize('source_name', ['PMR BITUNG', SOURCE_PROJECT])
def test_loader_supports_existing_alias_but_requires_destination_scope(tmp_path, source_name):
    target = tmp_path / '9' / '47.json'
    target.parent.mkdir()
    source = dict(version=VERSION, tenant_id=9, site_id=47, source_project=source_name,
                  filename='fixture.xlsx', fingerprint='fixture', source_notes=[], rates=[
                      dict(key='07:SO', month=7, position='SO', scheduled_days='20', components=[
                          dict(code=code, name=name, locator=f'Lookup!{col}6', value='0')
                          for code, name, col in COMPONENTS])])
    target.write_text(json.dumps(source), encoding='utf-8')
    loaded = load_source(tmp_path, tenant_id=9, site_id=47, project_name=SOURCE_PROJECT)
    assert loaded['source_project'] == SOURCE_PROJECT
    assert load_source(tmp_path, tenant_id=9, site_id=47, project_name='Other Project') is None
    assert load_source(tmp_path, tenant_id=10, site_id=47, project_name=SOURCE_PROJECT) is None
    assert load_source(tmp_path, tenant_id=9, site_id=7, project_name=SOURCE_PROJECT) is None
    source['source_project'] = ['invalid']
    target.write_text(json.dumps(source), encoding='utf-8')
    assert load_source(tmp_path, tenant_id=9, site_id=47, project_name=SOURCE_PROJECT) is None
