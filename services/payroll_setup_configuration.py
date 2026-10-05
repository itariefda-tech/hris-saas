"""Versioned Project setup drafts. Monetary rates remain owned by Compensation.

No schema installation on reads, no approval or final calculation authority here.
"""
from dataclasses import asdict
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
import hashlib
import json
import re
import sqlite3
from decimal import Decimal

from services.payroll_components import proposed_gmi_components
from services.payroll_compensation import CompensationService
from services.payroll_setup import COMPONENTS, normalized_project_name, SOURCE_PROJECT

VERSION = 'payroll.project-configuration.v1'
MIGRATION = Path(__file__).resolve().parents[1] / 'migrations/20261005_payroll_setup_employee_configuration.sql'
RATE_CODES = {c[0] for c in COMPONENTS}
CATALOGUE = {c.code: c for c in proposed_gmi_components()}
OTHER_CODES = set(CATALOGUE) - RATE_CODES
STATUTORY_CODES = {code for code in OTHER_CODES if CATALOGUE[code].source in ('bpjs', 'tax')}
SETTINGS = {'effective_from', 'effective_to', 'pay_date', 'tax_period', 'bpjs_period',
            'rounding', 'absence_method', 'tax_method', 'tax_rule_reference', 'bpjs_rule_reference', 'bpjs_programs'}
PROGRAMS = ('JKK','JKM','JHT','JP','HEALTH')
PROGRAM_FIELDS = {'program','employer_rate_percent','employee_rate_percent','wage_basis',
                  'minimum_base','cap_mode','maximum_base','risk_class','rule_reference'}


def program_defaults():
    return [dict(program=program,employer_rate_percent='',employee_rate_percent='',wage_basis='UNRESOLVED',
                 minimum_base='',cap_mode='UNRESOLVED',maximum_base='',risk_class='',rule_reference='') for program in PROGRAMS]


class SetupConfigurationError(ValueError):
    def __init__(self, code, status=422):
        self.code, self.http_status = code, status
        super().__init__(code)


def dump(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)


def digest(value):
    return hashlib.sha256(dump(value).encode()).hexdigest()


def period_dates(period):
    if not isinstance(period, str) or not re.fullmatch(r'\d{4}-\d{2}', period):
        raise SetupConfigurationError('SETUP_INVALID_PERIOD')
    try:
        year, month = map(int, period.split('-'))
        if not 1900 <= year <= 9998: raise ValueError()
        first = date(year, month, 1)
    except ValueError as exc:
        raise SetupConfigurationError('SETUP_INVALID_PERIOD') from exc
    return (first - timedelta(days=1)).replace(day=16).isoformat(), first.replace(day=15).isoformat()


def install_schema(conn):
    """Explicit migration; requires the existing Compensation migration first."""
    if conn.in_transaction:
        raise SetupConfigurationError('SETUP_MIGRATION_TRANSACTION_OPEN', 409)
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='payroll_compensation_revisions'").fetchone():
        raise SetupConfigurationError('SETUP_COMPENSATION_MIGRATION_REQUIRED', 409)
    record = conn.execute("SELECT sql FROM sqlite_master WHERE name='payroll_compensation_records'").fetchone()
    if not record or 'EMPLOYEE_RATE' not in record[0]:
        raise SetupConfigurationError('SETUP_EMPLOYEE_COMPENSATION_MIGRATION_REQUIRED', 409)
    statements, buffer = [], ''
    for line in MIGRATION.read_text(encoding='utf-8').splitlines(True):
        buffer += line
        if sqlite3.complete_statement(buffer): statements.append(buffer); buffer = ''
    if buffer.strip(): raise SetupConfigurationError('SETUP_MIGRATION_INCOMPLETE', 409)
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('BEGIN IMMEDIATE')
    try:
        for statement in statements: conn.execute(statement)
        expected = sqlite3.connect(':memory:')
        try:
            expected.executescript(MIGRATION.read_text(encoding='utf-8'))
            for table in ('payroll_setup_configuration_revisions', 'payroll_setup_configuration_rate_links', 'payroll_setup_configuration_employee_links'):
                for pragma in ('table_info', 'foreign_key_list'):
                    if [tuple(r) for r in conn.execute(f'PRAGMA {pragma}({table})')] != list(expected.execute(f'PRAGMA {pragma}({table})')):
                        raise SetupConfigurationError('SETUP_SCHEMA_DRIFT', 409)
            for kind, name, sql in expected.execute("SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL AND type IN ('index','trigger')"):
                row = conn.execute('SELECT sql FROM sqlite_master WHERE type=? AND name=?', (kind, name)).fetchone()
                if not row or re.sub(r'\s+', '', row[0]) != re.sub(r'\s+', '', sql):
                    raise SetupConfigurationError('SETUP_SCHEMA_DRIFT', 409)
        finally: expected.close()
        conn.commit()
    except Exception:
        conn.rollback(); raise


class SetupConfigurationService:
    def __init__(self, conn, tenant_id, site_id, source):
        self.conn, self.tenant_id, self.site_id, self.source = conn, int(tenant_id), int(site_id), source
        conn.row_factory = sqlite3.Row

    def available(self):
        record=self.conn.execute("SELECT sql FROM sqlite_master WHERE name='payroll_compensation_records'").fetchone()
        if not record or 'EMPLOYEE_RATE' not in record[0]: return False
        return all(self.conn.execute('SELECT 1 FROM sqlite_master WHERE type=\'table\' AND name=?', (name,)).fetchone()
                   for name in ('payroll_setup_configuration_revisions', 'payroll_setup_configuration_rate_links', 'payroll_setup_configuration_employee_links', 'payroll_compensation_revisions'))

    def _scope(self):
        site = self.conn.execute('SELECT name FROM sites WHERE id=? AND tenant_id=?', (self.site_id, self.tenant_id)).fetchone()
        if not site or normalized_project_name(site['name']) != SOURCE_PROJECT:
            raise SetupConfigurationError('SETUP_SCOPE_DENIED', 404)
        if self.source['tenant_id'] != self.tenant_id or self.source['site_id'] != self.site_id:
            raise SetupConfigurationError('SETUP_SOURCE_SCOPE_DENIED', 404)

    def latest(self, period):
        period_dates(period); self._scope()
        if not self.available(): return None
        row = self.conn.execute('''SELECT * FROM payroll_setup_configuration_revisions
            WHERE tenant_id=? AND site_id=? AND period=? ORDER BY version_no DESC LIMIT 1''',
            (self.tenant_id, self.site_id, period)).fetchone()
        return self._read(row) if row else None

    def _read(self, row):
        data = {key: row[key] for key in ('id', 'version_no', 'state', 'period', 'reason', 'source_fingerprint', 'created_at')}
        for key in ('settings', 'components', 'rate_setups'): data[key] = json.loads(row[key + '_json'])
        compensation = CompensationService(self.conn, self.tenant_id, enabled=True)
        for slot in data['rate_setups']:
            rate = compensation.load(slot['compensation_revision_id'])
            slot['compensation_status'] = rate['status']
            slot['compensation_state_revision'] = rate['state_revision']
            slot['values'] = [{'code': line['component_code'], 'value': line['value_decimal'], 'unit': line['unit']}
                              for line in compensation.lines(rate['id'])]
            slot['source_current'] = any(isinstance(ref,dict) and ref.get('fingerprint')==self.source['fingerprint'] and ref.get('rate_key')==slot['rate_key']
                                        for ref in json.loads(rate['source_manifest_json']))
        data['source_current'] = row['source_fingerprint'] == self.source['fingerprint']
        return data

    def employees(self, period):
        start,end=period_dates(period)
        rows=self.conn.execute("""SELECT e.id,e.name,e.employee_number,a.id AS assignment_id,
            a.position_id,a.start_date,a.end_date,p.name AS position_name FROM assignments a
            JOIN employees e ON e.id=a.employee_id AND e.tenant_id=a.tenant_id
            LEFT JOIN positions p ON p.id=a.position_id AND p.tenant_id=a.tenant_id AND p.deleted_at IS NULL
            WHERE a.tenant_id=? AND a.site_id=? AND a.employee_id IS NOT NULL
            AND a.status IN ('ACTIVE','ENDED') AND a.start_date<=? AND (a.end_date IS NULL OR a.end_date>=?)
            ORDER BY e.name,e.id,a.id""",(self.tenant_id,self.site_id,end,start))
        grouped={}
        for row in rows:
            item=grouped.setdefault(row['id'],dict(employee_id=row['id'],name=row['name'],employee_number=row['employee_number'],assignments=[]))
            item['assignments'].append({k:row[k] for k in ('assignment_id','position_id','position_name','start_date','end_date')})
        for item in grouped.values():
            assignments=item['assignments']
            item['setup_eligible']=len(assignments)==1 and (assignments[0]['position_id'] is None or bool(assignments[0]['position_name']))
            item['position_id']=assignments[0]['position_id'] if item['setup_eligible'] else None
            item['position_name']=assignments[0]['position_name'] if item['setup_eligible'] else ''
        return list(grouped.values())

    def contract(self, period):
        start, end = period_dates(period); self._scope()
        try: payday = date(int(period[:4]),int(period[5:]),30).isoformat()
        except ValueError: payday = ''  # February fallback is not an accepted target policy.
        positions = [dict(r) for r in self.conn.execute('SELECT id,name FROM positions WHERE tenant_id=? AND deleted_at IS NULL ORDER BY name,id', (self.tenant_id,))]
        cohort = [dict(r) for r in self.conn.execute('''SELECT position_id,COUNT(DISTINCT employee_id) AS employee_count
            FROM assignments WHERE tenant_id=? AND site_id=? AND employee_id IS NOT NULL
            AND status IN ('ACTIVE','ENDED') AND start_date<=? AND (end_date IS NULL OR end_date>=?)
            GROUP BY position_id''', (self.tenant_id, self.site_id, end, start))]
        saved = self.latest(period)
        defaults = dict(effective_from=start, effective_to=end, pay_date=payday, tax_period=period,
                        bpjs_period=period, rounding='UNRESOLVED', absence_method='UNRESOLVED',
                        tax_method='UNRESOLVED', tax_rule_reference='', bpjs_rule_reference='',bpjs_programs=program_defaults())
        decision = self.source.get('configuration_defaults') or {}
        if decision.get('period') == period:
            for key in ('rounding','tax_method','tax_rule_reference'):
                if key in decision: defaults[key] = decision[key]
        return dict(version=VERSION, storage_available=self.available(), period_start=start, period_end=end,
            defaults=defaults,
            recommendation_reference=decision.get('recommendation_reference','') if decision.get('period')==period else '',
            component_catalogue=[asdict(CATALOGUE[c]) for c in sorted(OTHER_CODES)],
            positions=positions, cohort=cohort, employees=self.employees(period), saved=saved,
            compensation_scope='EMPLOYEE', legacy_position_rates_are_employee_rates=False,
            production_authorized=False, can_calculate_real_gmi=False,
            official_calculation_source='approved_timesheet_and_overtime',
            pending=self.review(saved, cohort) if saved else ['Konfigurasi periode belum tersimpan di server.'])

    def review(self, data, cohort):
        pending = []
        if not data['source_current']: pending.append('Sumber Excel berubah; tinjau dan simpan versi baru.')
        settings = data['settings']
        for key, label in (('pay_date','tanggal pembayaran'), ('rounding','pembulatan'), ('absence_method','perlakuan absen'),
                           ('tax_method','metode PPh21'), ('tax_rule_reference','referensi aturan PPh21'), ('bpjs_rule_reference','referensi aturan BPJS')):
            if settings[key] in ('', 'UNRESOLVED'): pending.append('Lengkapi ' + label + '.')
        for component in data['components']:
            if component['mode'] == 'UNRESOLVED' or (component['code'] in STATUTORY_CODES and not component['reference']):
                pending.append('Lengkapi sumber/perlakuan ' + CATALOGUE[component['code']].name + '.')
        for program in settings['bpjs_programs']:
            if any(program[key] in ('','UNRESOLVED') for key in ('employer_rate_percent','employee_rate_percent','wage_basis','minimum_base','cap_mode','rule_reference')) or program['program']=='JKK' and not program['risk_class']:
                pending.append('Lengkapi parameter applicable BPJS '+program['program']+'.')
        mapped = {r['employee_id']: r for r in data['rate_setups'] if r.get('employee_id')}
        if any(not r.get('employee_id') for r in data['rate_setups']):
            pending.append('Tarif Position lama disimpan sebagai riwayat; bukan penghasilan individual employee.')
        for row in self.employees(data['period']):
            slot = mapped.get(row['employee_id'])
            if not row['setup_eligible']: pending.append(f"Assignment employee ID {row['employee_id']} perlu ditinjau sebelum setup individual.")
            if not slot: pending.append(f"Penghasilan employee ID {row['employee_id']} belum tersimpan.")
            elif slot['compensation_status'] != 'APPROVED': pending.append(f"Penghasilan employee ID {row['employee_id']} masih {slot['compensation_status']}.")
            if slot and not slot['source_current']: pending.append(f"Sumber employee ID {row['employee_id']} berubah; tinjau revisinya.")
        pending.extend(['Treatment dan versi kebijakan komponen belum disahkan.',
                        'Attendance Calculation final, Timesheet approved/locked dan Overtime approved/locked perlu ditinjau.',
                        'Validasi statutory per employee dan payroll run belum selesai.'])
        return pending

    def save(self, actor_id, payload, request_key):
        self._scope()
        if not self.conn.execute('SELECT 1 FROM users WHERE id=? AND tenant_id=?', (actor_id,self.tenant_id)).fetchone():
            raise SetupConfigurationError('SETUP_ACTOR_SCOPE_DENIED',403)
        if not self.available(): raise SetupConfigurationError('SETUP_MIGRATION_REQUIRED', 503)
        if self.conn.in_transaction: raise SetupConfigurationError('SETUP_TRANSACTION_OPEN', 409)
        if not isinstance(payload, dict) or set(payload) != {'period','expected_version','source_fingerprint','settings','components','rate_setup','reason'}:
            raise SetupConfigurationError('SETUP_INVALID_PAYLOAD')
        start, end = period_dates(payload['period'])
        if payload['source_fingerprint'] != self.source['fingerprint']: raise SetupConfigurationError('SETUP_SOURCE_CHANGED', 409)
        if type(payload['expected_version']) is not int or payload['expected_version'] < 0: raise SetupConfigurationError('SETUP_INVALID_VERSION')
        if not re.fullmatch(r'[A-Za-z0-9._:-]{8,200}', str(request_key)): raise SetupConfigurationError('SETUP_REQUEST_KEY_REQUIRED')
        settings = payload['settings']
        if not isinstance(settings, dict) or set(settings) != SETTINGS or any(not isinstance(v, str) or len(v)>500 for k,v in settings.items() if k!='bpjs_programs'):
            raise SetupConfigurationError('SETUP_INVALID_SETTINGS')
        programs = settings['bpjs_programs']
        if not isinstance(programs,list) or len(programs)!=len(PROGRAMS) or {p.get('program') for p in programs if isinstance(p,dict)} != set(PROGRAMS):
            raise SetupConfigurationError('SETUP_BPJS_PROGRAMS_INCOMPLETE')
        from services.payroll_setup import setup_decimal
        for program in programs:
            if set(program)!=PROGRAM_FIELDS or any(not isinstance(v,str) or len(v)>500 for v in program.values()):
                raise SetupConfigurationError('SETUP_INVALID_BPJS_PROGRAM')
            for key in ('employer_rate_percent','employee_rate_percent','minimum_base','maximum_base'):
                if program[key]: setup_decimal(program[key],maximum='100' if 'percent' in key else '1000000000000')
            if program['wage_basis'] not in ('UNRESOLVED','EMPLOYEE_MEMBERSHIP_WAGE','COMPONENT_RULE') or program['cap_mode'] not in ('UNRESOLVED','NONE','AMOUNT'):
                raise SetupConfigurationError('SETUP_INVALID_BPJS_PROGRAM')
            if program['cap_mode']=='AMOUNT' and not program['maximum_base'] or program['cap_mode']!='AMOUNT' and program['maximum_base']:
                raise SetupConfigurationError('SETUP_INVALID_BPJS_CAP')
            if program['minimum_base'] and program['maximum_base'] and Decimal(program['minimum_base'])>Decimal(program['maximum_base']):
                raise SetupConfigurationError('SETUP_INVALID_BPJS_CAP')
        if (settings['effective_from'], settings['effective_to']) != (start, end): raise SetupConfigurationError('SETUP_EFFECTIVE_PERIOD_MISMATCH')
        for key in ('tax_period','bpjs_period'): period_dates(settings[key])
        if settings['pay_date']:
            try:
                if date.fromisoformat(settings['pay_date']).isoformat() != settings['pay_date']: raise ValueError()
            except ValueError as exc: raise SetupConfigurationError('SETUP_INVALID_PAY_DATE') from exc
        for key, allowed in (('rounding',{'UNRESOLVED','HALF_UP_IDR'}),('absence_method',{'UNRESOLVED','BASE_FIX_OT_DIVISOR'}),
                             ('tax_method',{'UNRESOLVED','GROSS','NET','GROSS_UP'})):
            if settings[key] not in allowed: raise SetupConfigurationError('SETUP_INVALID_SETTINGS')
        components = payload['components']
        if not isinstance(components, list) or len(components) != len(OTHER_CODES): raise SetupConfigurationError('SETUP_COMPONENTS_INCOMPLETE')
        seen = set()
        for row in components:
            if not isinstance(row, dict) or set(row) != {'code','mode','reference'} or row['code'] not in OTHER_CODES or row['code'] in seen:
                raise SetupConfigurationError('SETUP_INVALID_COMPONENT')
            seen.add(row['code'])
            if not isinstance(row['reference'], str) or len(row['reference'])>500: raise SetupConfigurationError('SETUP_INVALID_COMPONENT')
            modes = {'CANONICAL','UNRESOLVED'} if row['code'] in STATUTORY_CODES else {'CANONICAL','UNRESOLVED','INACTIVE'}
            if row['code'] in ('ACTUAL_OT','UNPAID_ABSENCE'): modes = {'CANONICAL'}
            if row['code'] == 'WORKBOOK_TOTALS': modes = {'REFERENCE'}
            if row['mode'] not in modes: raise SetupConfigurationError('SETUP_INVALID_COMPONENT_TREATMENT')
        slot = payload['rate_setup']
        individual=isinstance(slot,dict) and 'employee_id' in slot
        if not isinstance(slot, dict) or set(slot) != ({'rate_key','position_id','compensation_revision_id','participation','employee_id'} if individual else {'rate_key','position_id','compensation_revision_id','participation'}):
            raise SetupConfigurationError('SETUP_INVALID_RATE_LINK')
        rate = next((r for r in self.source['rates'] if r['key']==slot['rate_key'] and r['month']==int(payload['period'][5:])), None)
        if not rate or (type(slot['compensation_revision_id']) is not int or slot['compensation_revision_id']<=0 or not(individual and slot['position_id'] is None) and (type(slot['position_id']) is not int or slot['position_id']<=0)):
            raise SetupConfigurationError('SETUP_INVALID_RATE_LINK')
        if individual:
            employee=next((e for e in self.employees(payload['period']) if e['employee_id']==slot['employee_id']),None)
            if type(slot['employee_id']) is not int or not employee or not employee['setup_eligible'] or employee['position_id']!=slot['position_id']:
                raise SetupConfigurationError('SETUP_EMPLOYEE_SCOPE_DENIED',404)
        participation = slot['participation']
        if not isinstance(participation,list) or len(participation)!=len(RATE_CODES) or {r.get('code') for r in participation if isinstance(r,dict)} != RATE_CODES:
            raise SetupConfigurationError('SETUP_RATE_COMPONENTS_INCOMPLETE')
        if any(set(r)!={'code','mode'} or r['mode'] not in ('ACTIVE','INACTIVE') or r['code']=='BASE' and r['mode']!='ACTIVE' for r in participation):
            raise SetupConfigurationError('SETUP_INVALID_RATE_TREATMENT')
        if individual and slot['position_id'] is None and any(r['code']=='POSITION_ALLOWANCE' and r['mode']=='ACTIVE' for r in participation):
            raise SetupConfigurationError('SETUP_POSITION_ALLOWANCE_REQUIRES_POSITION',422)
        if not isinstance(payload['reason'],str) or not 1 <= len(payload['reason'].strip()) <= 1000: raise SetupConfigurationError('SETUP_REASON_REQUIRED')
        normalized = {**payload, 'components':sorted(components,key=lambda r:r['code']),
                      'rate_setup':{**slot,'participation':sorted(participation,key=lambda r:r['code'])}}
        key_hash = hashlib.sha256(request_key.encode()).hexdigest()
        payload_hash = digest({'actor_id':actor_id,'site_id':self.site_id,'payload':normalized})
        self.conn.execute('BEGIN IMMEDIATE')
        try:
            receipt = self.conn.execute('SELECT * FROM payroll_setup_configuration_revisions WHERE tenant_id=? AND request_key_hash=?', (self.tenant_id,key_hash)).fetchone()
            if receipt:
                if receipt['payload_hash'] != payload_hash: raise SetupConfigurationError('SETUP_REQUEST_KEY_REUSED',409)
                result = self._read(receipt)
                self.conn.rollback(); return result
            latest = self.latest(payload['period'])
            if (latest['version_no'] if latest else 0) != payload['expected_version']: raise SetupConfigurationError('SETUP_STALE_VERSION',409)
            if individual:
                employee=next((e for e in self.employees(payload['period']) if e['employee_id']==slot['employee_id']),None)
                if not employee or not employee['setup_eligible'] or employee['position_id']!=slot['position_id']:
                    raise SetupConfigurationError('SETUP_EMPLOYEE_SCOPE_DENIED',404)
            service = CompensationService(self.conn,self.tenant_id,enabled=True)
            comp = service.load(slot['compensation_revision_id'])
            if slot['position_id'] is not None and not self.conn.execute('SELECT 1 FROM positions WHERE id=? AND tenant_id=? AND deleted_at IS NULL', (slot['position_id'],self.tenant_id)).fetchone():
                raise SetupConfigurationError('SETUP_POSITION_SCOPE_DENIED',404)
            if any(comp[k] != v for k,v in (('site_id',self.site_id),('position_id',slot['position_id']),('record_type','EMPLOYEE_RATE' if individual else 'SITE_POSITION_RATE'),('effective_from',start),('effective_to',end))):
                raise SetupConfigurationError('SETUP_COMPENSATION_SCOPE_MISMATCH',409)
            if individual and comp['employee_id']!=slot['employee_id']:
                raise SetupConfigurationError('SETUP_COMPENSATION_EMPLOYEE_MISMATCH',409)
            if comp['status'] not in ('DRAFT','PENDING_APPROVAL','APPROVED'): raise SetupConfigurationError('SETUP_COMPENSATION_INACTIVE',409)
            references = json.loads(comp['source_manifest_json'])
            if not any(isinstance(r,dict) and r.get('fingerprint')==self.source['fingerprint'] and r.get('rate_key')==slot['rate_key'] for r in references):
                raise SetupConfigurationError('SETUP_COMPENSATION_SOURCE_MISMATCH',409)
            lines = service.lines(comp['id'])
            if any(line['currency']!='IDR' or line['unit'] not in ('MONTHLY','DAY','SHIFT') or Decimal(line['value_decimal'])<0 for line in lines):
                raise SetupConfigurationError('SETUP_INVALID_RATE_VALUE')
            if any(line['component_code'] in ('BASE','FIX_OT','POSITION_ALLOWANCE') and line['unit']!='MONTHLY' for line in lines):
                raise SetupConfigurationError('SETUP_MONTHLY_RATE_UNIT_REQUIRED')
            if {l['component_code'] for l in lines} != {r['code'] for r in participation if r['mode']=='ACTIVE'}:
                raise SetupConfigurationError('SETUP_COMPENSATION_COMPONENT_MISMATCH',409)
            rate_setups = [dict(r) for r in (latest['rate_setups'] if latest else [])
                           if (r.get('employee_id') != slot['employee_id'] if individual else r.get('employee_id') or r['rate_key'] != slot['rate_key'])]
            for r in rate_setups:
                for key in ('compensation_status','compensation_state_revision','values','source_current'): r.pop(key,None)
            if not individual and any(not r.get('employee_id') and r['position_id']==slot['position_id'] for r in rate_setups):
                raise SetupConfigurationError('SETUP_POSITION_MAPPING_DUPLICATE',409)
            rate_setups.append(normalized['rate_setup']); rate_setups.sort(key=lambda r:(r.get('employee_id') or 0,r['rate_key']))
            cur = self.conn.execute('''INSERT INTO payroll_setup_configuration_revisions
              (tenant_id,site_id,period,version_no,previous_revision_id,source_fingerprint,settings_json,components_json,rate_setups_json,reason,created_by_user_id,created_at,request_key_hash,payload_hash)
              VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''', (self.tenant_id,self.site_id,payload['period'],payload['expected_version']+1,latest['id'] if latest else None,
              self.source['fingerprint'],dump(settings),dump(normalized['components']),dump(rate_setups),payload['reason'].strip(),actor_id,
              datetime.now(timezone.utc).isoformat(),key_hash,payload_hash))
            for link in rate_setups:
                if link.get('employee_id'):
                    self.conn.execute('INSERT INTO payroll_setup_configuration_employee_links VALUES (?,?,?,?,?,?)',
                                      (cur.lastrowid,self.tenant_id,link['employee_id'],link['rate_key'],link['position_id'],link['compensation_revision_id']))
                else:
                    self.conn.execute('INSERT INTO payroll_setup_configuration_rate_links VALUES (?,?,?,?,?)',
                                      (cur.lastrowid,self.tenant_id,link['rate_key'],link['position_id'],link['compensation_revision_id']))
            result = self._read(self.conn.execute('SELECT * FROM payroll_setup_configuration_revisions WHERE id=?',(cur.lastrowid,)).fetchone())
            self.conn.commit(); return result
        except Exception:
            self.conn.rollback(); raise
