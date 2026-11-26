"""Versioned Project setup drafts. Monetary rates remain owned by Compensation.

No schema installation on reads, no approval or final calculation authority here.
"""
from copy import deepcopy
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
from services.payroll_setup import COMPONENTS

VERSION = 'payroll.project-configuration.v1'
MIGRATION = Path(__file__).resolve().parents[1] / 'migrations/20261005_payroll_setup_employee_configuration.sql'
EMPLOYEE_POLICY_MIGRATION = Path(__file__).resolve().parents[1] / 'migrations/20261026_payroll_employee_policy_revisions.sql'
RATE_CODES = {c[0] for c in COMPONENTS}
CATALOGUE = {c.code: c for c in proposed_gmi_components()}
OTHER_CODES = set(CATALOGUE) - RATE_CODES
STATUTORY_CODES = {code for code in OTHER_CODES if CATALOGUE[code].source in ('bpjs', 'tax')}
SETTINGS = {'effective_from', 'effective_to', 'pay_date', 'tax_period', 'bpjs_period',
            'rounding', 'absence_method', 'tax_method', 'tax_rule_reference', 'bpjs_rule_reference', 'bpjs_programs'}
PROGRAMS = ('JKK','JKM','JHT','JP','HEALTH')
PROGRAM_FIELDS = {'program','employer_rate_percent','employee_rate_percent','wage_basis',
                  'minimum_base','cap_mode','maximum_base','risk_class','rule_reference'}
PROJECT_POLICY_FIELDS = {'project_schedule_days', 'project_schedule_status', 'corp_rate_formula',
                         'corp_rate_status', 'daily_treatment', 'daily_status',
                         'external_overtime_treatment', 'external_overtime_status', 'source_reference'}
POLICY_STATUSES = {'UNRESOLVED', 'OBSERVED_PATTERN', 'USER_CONFIRMED'}
POLICY_EVIDENCE_RULES = ('project_schedule', 'corp_rate', 'daily', 'external_overtime')
POLICY_EVIDENCE_CLASSES = {'UNRESOLVED', 'SOURCE_CONFIRMED', 'SOURCE_RECONCILED',
                           'DESIGN_DEFAULT', 'COMPLIANCE_UNVERIFIED'}
PAYROLL_CALCULATION_SCHEMES = {'PRORATED_ATTENDANCE', 'FULL_MONTHLY_DEDUCTION'}


def project_policy_defaults():
    return dict(project_schedule_days='', project_schedule_status='UNRESOLVED',
                corp_rate_formula='UNRESOLVED', corp_rate_status='UNRESOLVED',
                daily_treatment='UNRESOLVED', daily_status='UNRESOLVED',
                external_overtime_treatment='UNRESOLVED', external_overtime_status='UNRESOLVED',
                source_reference='', evidence=policy_evidence_defaults())


def policy_evidence_defaults():
    return {rule: {'classification': 'UNRESOLVED', 'reference': '', 'source_version': ''}
            for rule in POLICY_EVIDENCE_RULES}


def policy_with_evidence(policy):
    result = {**project_policy_defaults(), **(policy or {})}
    result['evidence'] = {**policy_evidence_defaults(), **(result.get('evidence') or {})}
    return result


def empty_policy_settings(period, dates=None):
    start, end = dates or period_dates(period)
    return dict(effective_from=start, effective_to=end, pay_date='', tax_period=period,
                bpjs_period=period, rounding='UNRESOLVED', absence_method='UNRESOLVED',
                tax_method='UNRESOLVED', tax_rule_reference='', bpjs_rule_reference='',
                bpjs_programs=program_defaults(), project_policy=project_policy_defaults())


def empty_policy_components():
    components = []
    for code in sorted(OTHER_CODES):
        if code in ('ACTUAL_OT', 'UNPAID_ABSENCE'):
            mode, reference = 'CANONICAL', 'Approved/locked operational source; treatment pending review.'
        elif code == 'WORKBOOK_TOTALS':
            mode, reference = 'REFERENCE', 'Workbook total is reference evidence only.'
        else:
            mode, reference = 'UNRESOLVED', 'Awaiting owner verification.'
        components.append(dict(code=code, mode=mode, reference=reference))
    return components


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


def install_employee_policy_schema(conn):
    """Install immutable Employee-scope policy revisions explicitly."""
    if conn.in_transaction:
        raise SetupConfigurationError('SETUP_MIGRATION_TRANSACTION_OPEN', 409)
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='payroll_setup_configuration_revisions'").fetchone():
        raise SetupConfigurationError('SETUP_POLICY_MIGRATION_REQUIRED', 409)
    statements, buffer = [], ''
    for line in EMPLOYEE_POLICY_MIGRATION.read_text(encoding='utf-8').splitlines(True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            statements.append(buffer)
            buffer = ''
    if buffer.strip():
        raise SetupConfigurationError('SETUP_MIGRATION_INCOMPLETE', 409)
    conn.execute('PRAGMA foreign_keys=ON')
    conn.execute('BEGIN IMMEDIATE')
    try:
        for statement in statements:
            conn.execute(statement)
        expected = sqlite3.connect(':memory:')
        try:
            expected.executescript(EMPLOYEE_POLICY_MIGRATION.read_text(encoding='utf-8'))
            table = 'payroll_setup_employee_policy_revisions'
            for pragma in ('table_info', 'foreign_key_list', 'index_list'):
                if [tuple(row) for row in conn.execute(f'PRAGMA {pragma}({table})')] != list(expected.execute(f'PRAGMA {pragma}({table})')):
                    raise SetupConfigurationError('SETUP_EMPLOYEE_POLICY_SCHEMA_DRIFT', 409)
            for kind, name, sql in expected.execute("SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL AND type IN ('index','trigger')"):
                row = conn.execute('SELECT sql FROM sqlite_master WHERE type=? AND name=?', (kind, name)).fetchone()
                if not row or re.sub(r'\s+', '', row[0]) != re.sub(r'\s+', '', sql):
                    raise SetupConfigurationError('SETUP_EMPLOYEE_POLICY_SCHEMA_DRIFT', 409)
        finally:
            expected.close()
        conn.commit()
    except Exception:
        conn.rollback()
        raise


class SetupConfigurationService:
    def __init__(self, conn, tenant_id, site_id, source):
        self.conn, self.tenant_id, self.site_id, self.source = conn, int(tenant_id), int(site_id), source
        conn.row_factory = sqlite3.Row

    def available(self):
        record=self.conn.execute("SELECT sql FROM sqlite_master WHERE name='payroll_compensation_records'").fetchone()
        if not record or 'EMPLOYEE_RATE' not in record[0]: return False
        return all(self.conn.execute('SELECT 1 FROM sqlite_master WHERE type=\'table\' AND name=?', (name,)).fetchone()
                   for name in ('payroll_setup_configuration_revisions', 'payroll_setup_configuration_rate_links', 'payroll_setup_configuration_employee_links', 'payroll_compensation_revisions'))

    def employee_policy_available(self):
        return bool(self.available() and self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='payroll_setup_employee_policy_revisions'"
        ).fetchone())

    def _scope(self):
        site = self.conn.execute('SELECT id FROM sites WHERE id=? AND tenant_id=?', (self.site_id, self.tenant_id)).fetchone()
        if not site:
            raise SetupConfigurationError('SETUP_SCOPE_DENIED', 404)
        if self.source['tenant_id'] != self.tenant_id or self.source['site_id'] != self.site_id:
            raise SetupConfigurationError('SETUP_SOURCE_SCOPE_DENIED', 404)

    def _policy_period_dates(self, period):
        start, end = period_dates(period)
        site = self.conn.execute("SELECT payroll_cutoff_scheme FROM sites WHERE id=? AND tenant_id=?",
                                 (self.site_id, self.tenant_id)).fetchone()
        if site and site["payroll_cutoff_scheme"] != "MID_MONTH":
            first = date.fromisoformat(period + "-01")
            next_month = first.replace(year=first.year + 1, month=1) if first.month == 12 else first.replace(month=first.month + 1)
            return first.isoformat(), (next_month - timedelta(days=1)).isoformat()
        return start, end

    def latest(self, period):
        period_dates(period); self._scope()
        if not self.available(): return None
        row = self.conn.execute('''SELECT * FROM payroll_setup_configuration_revisions
            WHERE tenant_id=? AND site_id=? AND period=? ORDER BY version_no DESC LIMIT 1''',
            (self.tenant_id, self.site_id, period)).fetchone()
        if not row:
            row = self.conn.execute('''SELECT * FROM payroll_setup_configuration_revisions
                WHERE tenant_id=? AND site_id=? AND period<=? ORDER BY period DESC, version_no DESC LIMIT 1''',
                (self.tenant_id, self.site_id, period)).fetchone()
        return self._read(row) if row else None

    def _employee_scope(self, employee_id, period):
        if type(employee_id) is not int or employee_id <= 0:
            raise SetupConfigurationError('SETUP_EMPLOYEE_REQUIRED')
        start, end = self._policy_period_dates(period)
        row = self.conn.execute('''SELECT e.id,e.name
            FROM employees e
            WHERE e.id=? AND e.tenant_id=? AND EXISTS (
                SELECT 1 FROM assignments a JOIN sites s
                  ON s.id=a.site_id AND s.tenant_id=a.tenant_id
                WHERE a.employee_id=e.id AND a.tenant_id=e.tenant_id
                  AND a.site_id=? AND upper(a.status) IN ('ACTIVE','ENDED')
                  AND a.start_date<=? AND (a.end_date IS NULL OR a.end_date='' OR a.end_date>=?)
            )''', (employee_id, self.tenant_id, self.site_id, end, start)).fetchone()
        if not row:
            raise SetupConfigurationError('SETUP_EMPLOYEE_SCOPE_DENIED', 403)
        return dict(row)

    def latest_employee_policy(self, period, employee_id):
        period_dates(period)
        self._scope()
        self._employee_scope(employee_id, period)
        if not self.employee_policy_available():
            raise SetupConfigurationError('SETUP_EMPLOYEE_POLICY_MIGRATION_REQUIRED', 503)
        row = self.conn.execute('''SELECT * FROM payroll_setup_employee_policy_revisions
            WHERE tenant_id=? AND site_id=? AND employee_id=? AND period=?
            ORDER BY version_no DESC LIMIT 1''',
            (self.tenant_id, self.site_id, employee_id, period)).fetchone()
        if not row:
            row = self.conn.execute('''SELECT * FROM payroll_setup_employee_policy_revisions
                WHERE tenant_id=? AND site_id=? AND employee_id=? AND period<=?
                ORDER BY period DESC, version_no DESC LIMIT 1''',
                (self.tenant_id, self.site_id, employee_id, period)).fetchone()
        return self._read(row) if row else None

    def policy_contract(self, period, employee_id=None):
        from services.payroll_bpjs import defaults as bpjs_defaults, contract as bpjs_contract, finance_membership
        self._scope()
        project_default = self.latest(period) if employee_id is not None else None
        if employee_id is None:
            saved = self.latest(period)
        else:
            saved = self.latest_employee_policy(period, employee_id)
        effective = saved or project_default
        settings = deepcopy(effective['settings']) if effective else empty_policy_settings(period, self._policy_period_dates(period))
        project_policy_data = deepcopy((effective.get('project_policy') if effective else None) or settings.get('project_policy') or project_policy_defaults())
        components_data = deepcopy(effective['components']) if effective else empty_policy_components()

        # If inspecting employee scope, merge project_default fallbacks for missing/unresolved fields
        if employee_id is not None and project_default:
            proj_settings = project_default.get('settings') or {}
            for k, v in proj_settings.items():
                if k not in ('bpjs_policy', 'pph21_policy', 'bpjs_programs'):
                    if (not settings.get(k) or settings.get(k) == 'UNRESOLVED') and v and v != 'UNRESOLVED':
                        settings[k] = v
            proj_policy = project_default.get('project_policy') or proj_settings.get('project_policy') or {}
            for k, v in proj_policy.items():
                if k != 'evidence':
                    if (not project_policy_data.get(k) or project_policy_data.get(k) == 'UNRESOLVED') and v and v != 'UNRESOLVED':
                        project_policy_data[k] = v
            for row in components_data:
                if row.get('mode') == 'UNRESOLVED':
                    p_row = next((p for p in project_default.get('components', []) if p['code'] == row['code']), None)
                    if p_row and p_row.get('mode') != 'UNRESOLVED':
                        row['mode'] = p_row['mode']
                        if not row.get('reference'): row['reference'] = p_row.get('reference', '')

        project_bpjs = project_default['settings'].get('bpjs_policy') if project_default else None
        bpjs = bpjs_contract(settings.get('bpjs_policy') or bpjs_defaults(), settings['bpjs_period'],
            employee=employee_id is not None,
            finance=finance_membership(self.conn, self.tenant_id, employee_id) if employee_id is not None else None,
            saved=bool(saved and saved['settings'].get('bpjs_policy')),
            project_policy=project_bpjs)
        settings['bpjs_policy'] = bpjs['policy']
        site = self.conn.execute('SELECT payroll_calculation_scheme FROM sites WHERE id=? AND tenant_id=?',
                                 (self.site_id, self.tenant_id)).fetchone()
        return dict(period=period, saved=saved, settings=settings,
                    project_policy=policy_with_evidence(project_policy_data),
                    payroll_calculation_scheme=site['payroll_calculation_scheme'] if site else 'PRORATED_ATTENDANCE',
                    components=components_data,
                    effective_scope='employee' if saved and employee_id is not None else 'project',
                    project_default_version=project_default['version_no'] if project_default else 0,
                    component_catalogue=[asdict(CATALOGUE[c]) for c in sorted(OTHER_CODES)],
                    storage_available=self.available(), state='DRAFT',
                    can_calculate_payroll=False, bpjs=bpjs, pph21=self._pph21_contract(settings, employee_id, bool(saved)))

    def _pph21_contract(self, settings, employee_id=None, saved=False):
        from services.payroll_pph21 import defaults, contract, finance_tax, employer_option
        tax_period = settings.get('tax_period')
        finance = finance_tax(self.conn, self.tenant_id, employee_id, period=tax_period) if employee_id is not None else None
        result = contract(settings.get('pph21_policy') or defaults(), settings['tax_period'], settings['tax_method'],
            employee=employee_id is not None, saved=bool(saved and settings.get('pph21_policy')),
            finance=finance)
        result['employer_option'] = employer_option(self.conn, self.tenant_id)
        return result

    def save_policy_draft(self, actor_id, payload, request_key, employee_id=None):
        """Append a Project- or Employee-scoped policy draft without writing rates."""
        self._scope()
        if employee_id is None:
            if not self.available(): raise SetupConfigurationError('SETUP_MIGRATION_REQUIRED', 503)
        elif not self.employee_policy_available():
            raise SetupConfigurationError('SETUP_EMPLOYEE_POLICY_MIGRATION_REQUIRED', 503)
        if self.conn.in_transaction: raise SetupConfigurationError('SETUP_TRANSACTION_OPEN', 409)
        if not self.conn.execute('SELECT 1 FROM users WHERE id=? AND tenant_id=?', (actor_id, self.tenant_id)).fetchone():
            raise SetupConfigurationError('SETUP_ACTOR_SCOPE_DENIED', 403)
        required = {'period', 'expected_version', 'settings', 'project_policy', 'components', 'reason'}
        optional = {'payroll_calculation_scheme'}
        if not isinstance(payload, dict) or set(payload) not in (
                required | ({'expected_project_version'} if employee_id is not None else set()),
                required | optional | ({'expected_project_version'} if employee_id is not None else set())):
            raise SetupConfigurationError('SETUP_INVALID_PAYLOAD')
        calculation_scheme = payload.get('payroll_calculation_scheme')
        if calculation_scheme is not None and calculation_scheme not in PAYROLL_CALCULATION_SCHEMES:
            raise SetupConfigurationError('PAYROLL_CALCULATION_SCHEME_INVALID', 422)
        period = payload['period']
        start, end = self._policy_period_dates(period)
        if employee_id is not None:
            self._employee_scope(employee_id, period)
        if type(payload['expected_version']) is not int or payload['expected_version'] < 0:
            raise SetupConfigurationError('SETUP_INVALID_VERSION')
        if employee_id is not None and (type(payload['expected_project_version']) is not int or payload['expected_project_version'] < 0):
            raise SetupConfigurationError('SETUP_INVALID_VERSION')
        if not re.fullmatch(r'[A-Za-z0-9._:-]{8,200}', str(request_key)):
            raise SetupConfigurationError('SETUP_REQUEST_KEY_REQUIRED')
        reason = payload['reason']
        if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 1000:
            raise SetupConfigurationError('SETUP_REASON_REQUIRED')
        policy = payload['project_policy']
        if not isinstance(policy, dict) or set(policy) not in (PROJECT_POLICY_FIELDS, PROJECT_POLICY_FIELDS | {'evidence'}) or any(
                not isinstance(v, str) or len(v) > 500 for k, v in policy.items() if k != 'evidence'):
            raise SetupConfigurationError('SETUP_INVALID_PROJECT_POLICY')
        evidence = policy.get('evidence', policy_evidence_defaults())
        if not isinstance(evidence, dict) or set(evidence) != set(POLICY_EVIDENCE_RULES):
            raise SetupConfigurationError('SETUP_INVALID_POLICY_EVIDENCE')
        for item in evidence.values():
            if not isinstance(item, dict) or set(item) != {'classification', 'reference', 'source_version'} or any(
                    not isinstance(value, str) or len(value) > 500 for value in item.values()):
                raise SetupConfigurationError('SETUP_INVALID_POLICY_EVIDENCE')
            if item['classification'] not in POLICY_EVIDENCE_CLASSES or (
                    item['classification'] != 'UNRESOLVED' and
                    (not item['reference'].strip() or not item['source_version'].strip())):
                raise SetupConfigurationError('SETUP_INVALID_POLICY_EVIDENCE')
        evidence_values = {'project_schedule': 'project_schedule_days', 'corp_rate': 'corp_rate_formula',
                           'daily': 'daily_treatment', 'external_overtime': 'external_overtime_treatment'}
        for rule, value_key in evidence_values.items():
            if evidence[rule]['classification'] != 'UNRESOLVED' and policy[value_key] in ('', 'UNRESOLVED'):
                raise SetupConfigurationError('SETUP_POLICY_EVIDENCE_VALUE_REQUIRED')
        policy = {**policy, 'evidence': evidence}
        for key in ('project_schedule_status', 'corp_rate_status', 'daily_status', 'external_overtime_status'):
            if policy[key] not in POLICY_STATUSES: raise SetupConfigurationError('SETUP_INVALID_PROJECT_POLICY')
        if policy['corp_rate_formula'] not in ('UNRESOLVED', 'BASE_PLUS_FIX_OT_OVER_PROJECT_SCHEDULE') or policy['daily_treatment'] not in ('UNRESOLVED', 'ATTENDANCE_DUTY_BASED', 'FIXED_FULL') or policy['external_overtime_treatment'] not in ('UNRESOLVED', 'SEPARATE_EARNING'):
            raise SetupConfigurationError('SETUP_INVALID_PROJECT_POLICY')
        days = policy['project_schedule_days']
        if days and (not days.isascii() or not days.isdecimal() or not 1 <= int(days) <= 366):
            raise SetupConfigurationError('SETUP_INVALID_PROJECT_SCHEDULE')
        for value_key, status_key in (('project_schedule_days','project_schedule_status'), ('corp_rate_formula','corp_rate_status'), ('daily_treatment','daily_status'), ('external_overtime_treatment','external_overtime_status')):
            if policy[status_key] != 'UNRESOLVED' and not policy[value_key] or policy[status_key] != 'UNRESOLVED' and policy[value_key] == 'UNRESOLVED':
                raise SetupConfigurationError('SETUP_POLICY_STATUS_MISMATCH')
            if policy[status_key] == 'USER_CONFIRMED' and not policy['source_reference'].strip():
                raise SetupConfigurationError('SETUP_CONFIRMATION_REFERENCE_REQUIRED')
        incoming = payload['settings']
        editable = {'pay_date','tax_period','bpjs_period','rounding','absence_method','tax_method','tax_rule_reference','bpjs_rule_reference','bpjs_programs'}
        if not isinstance(incoming,dict) or not editable <= set(incoming) <= editable | {'bpjs_policy','pph21_policy'} or any(not isinstance(v,str) or len(v)>500 for k,v in incoming.items() if k not in ('bpjs_programs','bpjs_policy','pph21_policy')):
            raise SetupConfigurationError('SETUP_INVALID_SETTINGS')
        if 'bpjs_policy' in incoming:
            from services.payroll_bpjs import normalize, BpjsError, RULE_VERSION, rules
            try:
                if employee_id is not None:
                    project_default = self.latest(incoming['bpjs_period'])
                    proj_bpjs = project_default.get('settings', {}).get('bpjs_policy') if project_default else None
                    if proj_bpjs:
                        proj_part = proj_bpjs.get('participation') or {}
                        # 1. Fallback fields from project if not input
                        for field in ('minimum_wage', 'minimum_wage_region', 'minimum_wage_reference', 'company_registration_number', 'jkk_risk'):
                            if (not incoming['bpjs_policy'].get(field) or incoming['bpjs_policy'].get(field) == 'UNRESOLVED') and proj_bpjs.get(field) and proj_bpjs.get(field) != 'UNRESOLVED':
                                incoming['bpjs_policy'][field] = proj_bpjs[field]
                        # 2. If project is OFF -> personal MUST follow project (INACTIVE)
                        part = incoming['bpjs_policy'].setdefault('participation', {})
                        for prog in PROGRAMS:
                            if proj_part.get(prog) == 'INACTIVE':
                                part[prog] = 'INACTIVE'
                            elif part.get(prog) in (None, 'UNRESOLVED'):
                                part[prog] = 'ACTIVE'
                    part = incoming['bpjs_policy'].get('participation', {})
                    if any(v == 'INACTIVE' for v in part.values()) and not incoming['bpjs_policy'].get('nonparticipation_reason', '').strip():
                        incoming['bpjs_policy']['nonparticipation_reason'] = 'Tidak dicover oleh kebijakan Project'
                incoming = {**incoming, 'bpjs_policy': normalize(incoming['bpjs_policy'], employee=employee_id is not None),
                            'bpjs_rule_reference': RULE_VERSION}
                rules(incoming['bpjs_period'], incoming['bpjs_policy']['jkk_risk'])
            except BpjsError as exc:
                raise SetupConfigurationError(str(exc)) from exc
        if 'pph21_policy' in incoming:
            from services.payroll_pph21 import normalize as normalize_tax, Pph21Error, RULE_VERSION as TAX_VERSION, month
            try:
                incoming = {**incoming, 'pph21_policy': normalize_tax(incoming['pph21_policy'], employee=employee_id is not None),
                            'tax_rule_reference': TAX_VERSION}
                month(incoming['tax_period'])
            except Pph21Error as exc:
                raise SetupConfigurationError(str(exc)) from exc
        programs = incoming['bpjs_programs']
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
        for key in ('tax_period','bpjs_period'): period_dates(incoming[key])
        if incoming['pay_date']:
            try:
                if date.fromisoformat(incoming['pay_date']).isoformat() != incoming['pay_date']: raise ValueError()
            except ValueError as exc: raise SetupConfigurationError('SETUP_INVALID_PAY_DATE') from exc
        for key, allowed in (('rounding', {'UNRESOLVED','HALF_UP_IDR'}), ('absence_method', {'UNRESOLVED','BASE_FIX_OT_DIVISOR'}), ('tax_method', {'UNRESOLVED','GROSS','NET','GROSS_UP'})):
            if incoming[key] not in allowed: raise SetupConfigurationError('SETUP_INVALID_SETTINGS')
        components = payload['components']
        if not isinstance(components,list) or len(components)!=len(OTHER_CODES):
            raise SetupConfigurationError('SETUP_COMPONENTS_INCOMPLETE')
        seen = set()
        for row in components:
            if not isinstance(row,dict) or set(row)!={'code','mode','reference'} or row['code'] not in OTHER_CODES or row['code'] in seen:
                raise SetupConfigurationError('SETUP_INVALID_COMPONENT')
            seen.add(row['code'])
            if not isinstance(row['reference'],str) or len(row['reference'])>500:
                raise SetupConfigurationError('SETUP_INVALID_COMPONENT')
            modes = {'CANONICAL','UNRESOLVED'} if row['code'] in STATUTORY_CODES else {'CANONICAL','UNRESOLVED','INACTIVE'}
            if row['code'] in ('ACTUAL_OT','UNPAID_ABSENCE'): modes={'CANONICAL'}
            if row['code']=='WORKBOOK_TOTALS': modes={'REFERENCE'}
            if row['mode'] not in modes: raise SetupConfigurationError('SETUP_INVALID_COMPONENT_TREATMENT')
        if 'bpjs_policy' in incoming:
            components = [{**row, 'mode':'CANONICAL', 'reference': incoming['bpjs_policy']['rule_version']}
                          if CATALOGUE[row['code']].source == 'bpjs' else row for row in components]
        if 'pph21_policy' in incoming:
            components = [{**row, 'mode':'CANONICAL', 'reference': incoming['pph21_policy']['rule_version']}
                          if CATALOGUE[row['code']].source == 'tax' else row for row in components]
        normalized = {'period':period,'expected_version':payload['expected_version'], 'settings':incoming,
                      'project_policy':policy, 'components':sorted(components,key=lambda row:row['code']), 'reason':reason.strip()}
        if calculation_scheme is not None:
            normalized['payroll_calculation_scheme'] = calculation_scheme
        if employee_id is not None:
            normalized['expected_project_version'] = payload['expected_project_version']
        key_hash = hashlib.sha256(request_key.encode()).hexdigest()
        if employee_id is None:
            payload_hash = digest({'actor_id':actor_id,'site_id':self.site_id,'payload':normalized})
            table = 'payroll_setup_configuration_revisions'
        else:
            payload_hash = digest({'actor_id':actor_id,'site_id':self.site_id,'employee_id':employee_id,'payload':normalized})
            table = 'payroll_setup_employee_policy_revisions'
        self.conn.execute('BEGIN IMMEDIATE')
        try:
            receipt = self.conn.execute(f'SELECT * FROM {table} WHERE tenant_id=? AND request_key_hash=?', (self.tenant_id,key_hash)).fetchone()
            if receipt:
                if receipt['payload_hash'] != payload_hash: raise SetupConfigurationError('SETUP_REQUEST_KEY_REUSED',409)
                result = self._read(receipt); self.conn.rollback(); return result
            latest = self.latest(period) if employee_id is None else self.latest_employee_policy(period, employee_id)
            if (latest['version_no'] if latest else 0) != payload['expected_version']:
                raise SetupConfigurationError('SETUP_STALE_VERSION',409)
            if employee_id is not None and latest is None:
                project_default = self.latest(period)
                if (project_default['version_no'] if project_default else 0) != payload['expected_project_version']:
                    raise SetupConfigurationError('SETUP_STALE_PROJECT_DEFAULT',409)
            if calculation_scheme is not None:
                updated = self.conn.execute('''UPDATE sites SET payroll_calculation_scheme=?,updated_at=?
                    WHERE id=? AND tenant_id=?''',
                    (calculation_scheme, datetime.now(timezone.utc).isoformat(), self.site_id, self.tenant_id))
                if updated.rowcount != 1:
                    raise SetupConfigurationError('SETUP_PROJECT_REQUIRED', 404)
            settings = {**(latest['settings'] if latest else empty_policy_settings(period, (start, end))), **incoming,
                        'effective_from':start, 'effective_to':end, 'project_policy':policy}
            rate_setups = ([{k:v for k,v in slot.items() if k not in ('compensation_status','compensation_state_revision','values','source_current')}
                            for slot in latest['rate_setups']] if latest else []) if employee_id is None else []
            fingerprint = latest['source_fingerprint'] if latest else (
                f'policy:{self.tenant_id}:{self.site_id}:{period}' if employee_id is None
                else f'policy:{self.tenant_id}:{self.site_id}:employee:{employee_id}:{period}')
            created_at = datetime.now(timezone.utc).isoformat()
            if employee_id is None:
                cur = self.conn.execute('''INSERT INTO payroll_setup_configuration_revisions
                    (tenant_id,site_id,period,version_no,previous_revision_id,source_fingerprint,settings_json,
                     components_json,rate_setups_json,reason,created_by_user_id,created_at,request_key_hash,payload_hash)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                    (self.tenant_id,self.site_id,period,payload['expected_version']+1,latest['id'] if latest else None,
                     fingerprint,dump(settings),dump(normalized['components']),dump(rate_setups),reason.strip(),
                     actor_id,created_at,key_hash,payload_hash))
            else:
                cur = self.conn.execute('''INSERT INTO payroll_setup_employee_policy_revisions
                    (tenant_id,site_id,employee_id,period,version_no,previous_revision_id,source_fingerprint,
                     settings_json,components_json,rate_setups_json,reason,created_by_user_id,created_at,
                     request_key_hash,payload_hash)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                    (self.tenant_id,self.site_id,employee_id,period,payload['expected_version']+1,
                     latest['id'] if latest else None,fingerprint,dump(settings),dump(normalized['components']),
                     dump(rate_setups),reason.strip(),actor_id,created_at,key_hash,payload_hash))
            for slot in rate_setups:
                if slot.get('employee_id'):
                    self.conn.execute('INSERT INTO payroll_setup_configuration_employee_links VALUES (?,?,?,?,?,?)',
                                      (cur.lastrowid,self.tenant_id,slot['employee_id'],slot['rate_key'],slot['position_id'],slot['compensation_revision_id']))
                else:
                    self.conn.execute('INSERT INTO payroll_setup_configuration_rate_links VALUES (?,?,?,?,?)',
                                      (cur.lastrowid,self.tenant_id,slot['rate_key'],slot['position_id'],slot['compensation_revision_id']))
            result = self._read(self.conn.execute(f'SELECT * FROM {table} WHERE id=?',(cur.lastrowid,)).fetchone())
            self.conn.commit(); return result
        except Exception:
            self.conn.rollback(); raise

    def save_bulk_employee_policy_draft(self, actor_id, payload, request_key, employee_ids):
        """Append employee-scoped policy drafts for multiple employees in one transaction."""
        self._scope()
        if not self.employee_policy_available():
            raise SetupConfigurationError('SETUP_EMPLOYEE_POLICY_MIGRATION_REQUIRED', 503)
        if self.conn.in_transaction:
            raise SetupConfigurationError('SETUP_TRANSACTION_OPEN', 409)
        if not self.conn.execute('SELECT 1 FROM users WHERE id=? AND tenant_id=?', (actor_id, self.tenant_id)).fetchone():
            raise SetupConfigurationError('SETUP_ACTOR_SCOPE_DENIED', 403)
        if not isinstance(employee_ids, (list, tuple, set)) or not employee_ids:
            raise SetupConfigurationError('SETUP_EMPLOYEES_REQUIRED', 422)

        clean_ids = []
        for eid in employee_ids:
            try:
                val = int(eid)
                if val <= 0:
                    raise ValueError()
                if val not in clean_ids:
                    clean_ids.append(val)
            except (ValueError, TypeError):
                raise SetupConfigurationError('SETUP_EMPLOYEES_REQUIRED', 422)
        if not clean_ids:
            raise SetupConfigurationError('SETUP_EMPLOYEES_REQUIRED', 422)

        required = {'period', 'settings', 'project_policy', 'components', 'reason'}
        optional = {'payroll_calculation_scheme', 'expected_version', 'expected_project_version', 'employee_ids'}
        if not isinstance(payload, dict) or not required <= set(payload) <= (required | optional):
            raise SetupConfigurationError('SETUP_INVALID_PAYLOAD')

        calculation_scheme = payload.get('payroll_calculation_scheme')
        if calculation_scheme is not None and calculation_scheme not in PAYROLL_CALCULATION_SCHEMES:
            raise SetupConfigurationError('PAYROLL_CALCULATION_SCHEME_INVALID', 422)

        period = payload['period']
        start, end = self._policy_period_dates(period)
        for emp_id in clean_ids:
            self._employee_scope(emp_id, period)

        if not re.fullmatch(r'[A-Za-z0-9._:-]{8,200}', str(request_key)):
            raise SetupConfigurationError('SETUP_REQUEST_KEY_REQUIRED')
        reason = payload['reason']
        if not isinstance(reason, str) or not 1 <= len(reason.strip()) <= 1000:
            raise SetupConfigurationError('SETUP_REASON_REQUIRED')

        policy = payload['project_policy']
        if not isinstance(policy, dict) or set(policy) not in (PROJECT_POLICY_FIELDS, PROJECT_POLICY_FIELDS | {'evidence'}) or any(
                not isinstance(v, str) or len(v) > 500 for k, v in policy.items() if k != 'evidence'):
            raise SetupConfigurationError('SETUP_INVALID_PROJECT_POLICY')
        evidence = policy.get('evidence', policy_evidence_defaults())
        if not isinstance(evidence, dict) or set(evidence) != set(POLICY_EVIDENCE_RULES):
            raise SetupConfigurationError('SETUP_INVALID_POLICY_EVIDENCE')
        for item in evidence.values():
            if not isinstance(item, dict) or set(item) != {'classification', 'reference', 'source_version'} or any(
                    not isinstance(value, str) or len(value) > 500 for value in item.values()):
                raise SetupConfigurationError('SETUP_INVALID_POLICY_EVIDENCE')
            if item['classification'] not in POLICY_EVIDENCE_CLASSES or (
                    item['classification'] != 'UNRESOLVED' and
                    (not item['reference'].strip() or not item['source_version'].strip())):
                raise SetupConfigurationError('SETUP_INVALID_POLICY_EVIDENCE')
        evidence_values = {'project_schedule': 'project_schedule_days', 'corp_rate': 'corp_rate_formula',
                           'daily': 'daily_treatment', 'external_overtime': 'external_overtime_treatment'}
        for rule, value_key in evidence_values.items():
            if evidence[rule]['classification'] != 'UNRESOLVED' and policy[value_key] in ('', 'UNRESOLVED'):
                raise SetupConfigurationError('SETUP_POLICY_EVIDENCE_VALUE_REQUIRED')
        policy = {**policy, 'evidence': evidence}
        for key in ('project_schedule_status', 'corp_rate_status', 'daily_status', 'external_overtime_status'):
            if policy[key] not in POLICY_STATUSES:
                raise SetupConfigurationError('SETUP_INVALID_PROJECT_POLICY')
        if policy['corp_rate_formula'] not in ('UNRESOLVED', 'BASE_PLUS_FIX_OT_OVER_PROJECT_SCHEDULE') or policy['daily_treatment'] not in ('UNRESOLVED', 'ATTENDANCE_DUTY_BASED', 'FIXED_FULL') or policy['external_overtime_treatment'] not in ('UNRESOLVED', 'SEPARATE_EARNING'):
            raise SetupConfigurationError('SETUP_INVALID_PROJECT_POLICY')
        days = policy['project_schedule_days']
        if days and (not days.isascii() or not days.isdecimal() or not 1 <= int(days) <= 366):
            raise SetupConfigurationError('SETUP_INVALID_PROJECT_SCHEDULE')
        for value_key, status_key in (('project_schedule_days', 'project_schedule_status'), ('corp_rate_formula', 'corp_rate_status'), ('daily_treatment', 'daily_status'), ('external_overtime_treatment', 'external_overtime_status')):
            if policy[status_key] != 'UNRESOLVED' and not policy[value_key] or policy[status_key] != 'UNRESOLVED' and policy[value_key] == 'UNRESOLVED':
                raise SetupConfigurationError('SETUP_POLICY_STATUS_MISMATCH')
            if policy[status_key] == 'USER_CONFIRMED' and not policy['source_reference'].strip():
                raise SetupConfigurationError('SETUP_CONFIRMATION_REFERENCE_REQUIRED')

        incoming = payload['settings']
        editable = {'pay_date', 'tax_period', 'bpjs_period', 'rounding', 'absence_method', 'tax_method', 'tax_rule_reference', 'bpjs_rule_reference', 'bpjs_programs'}
        if not isinstance(incoming, dict) or not editable <= set(incoming) <= editable | {'bpjs_policy', 'pph21_policy'} or any(not isinstance(v, str) or len(v) > 500 for k, v in incoming.items() if k not in ('bpjs_programs', 'bpjs_policy', 'pph21_policy')):
            raise SetupConfigurationError('SETUP_INVALID_SETTINGS')

        programs = incoming['bpjs_programs']
        if not isinstance(programs, list) or len(programs) != len(PROGRAMS) or {p.get('program') for p in programs if isinstance(p, dict)} != set(PROGRAMS):
            raise SetupConfigurationError('SETUP_BPJS_PROGRAMS_INCOMPLETE')
        from services.payroll_setup import setup_decimal
        for program in programs:
            if set(program) != PROGRAM_FIELDS or any(not isinstance(v, str) or len(v) > 500 for v in program.values()):
                raise SetupConfigurationError('SETUP_INVALID_BPJS_PROGRAM')
            for key in ('employer_rate_percent', 'employee_rate_percent', 'minimum_base', 'maximum_base'):
                if program[key]:
                    setup_decimal(program[key], maximum='100' if 'percent' in key else '1000000000000')
            if program['wage_basis'] not in ('UNRESOLVED', 'EMPLOYEE_MEMBERSHIP_WAGE', 'COMPONENT_RULE') or program['cap_mode'] not in ('UNRESOLVED', 'NONE', 'AMOUNT'):
                raise SetupConfigurationError('SETUP_INVALID_BPJS_PROGRAM')
            if program['cap_mode'] == 'AMOUNT' and not program['maximum_base'] or program['cap_mode'] != 'AMOUNT' and program['maximum_base']:
                raise SetupConfigurationError('SETUP_INVALID_BPJS_CAP')
            if program['minimum_base'] and program['maximum_base'] and Decimal(program['minimum_base']) > Decimal(program['maximum_base']):
                raise SetupConfigurationError('SETUP_INVALID_BPJS_CAP')
        for key in ('tax_period', 'bpjs_period'):
            period_dates(incoming[key])
        if incoming['pay_date']:
            try:
                if date.fromisoformat(incoming['pay_date']).isoformat() != incoming['pay_date']:
                    raise ValueError()
            except ValueError as exc:
                raise SetupConfigurationError('SETUP_INVALID_PAY_DATE') from exc
        for key, allowed in (('rounding', {'UNRESOLVED', 'HALF_UP_IDR'}), ('absence_method', {'UNRESOLVED', 'BASE_FIX_OT_DIVISOR'}), ('tax_method', {'UNRESOLVED', 'GROSS', 'NET', 'GROSS_UP'})):
            if incoming[key] not in allowed:
                raise SetupConfigurationError('SETUP_INVALID_SETTINGS')

        components = payload['components']
        if not isinstance(components, list) or len(components) != len(OTHER_CODES):
            raise SetupConfigurationError('SETUP_COMPONENTS_INCOMPLETE')
        seen = set()
        for row in components:
            if not isinstance(row, dict) or set(row) != {'code', 'mode', 'reference'} or row['code'] not in OTHER_CODES or row['code'] in seen:
                raise SetupConfigurationError('SETUP_INVALID_COMPONENT')
            seen.add(row['code'])
            if not isinstance(row['reference'], str) or len(row['reference']) > 500:
                raise SetupConfigurationError('SETUP_INVALID_COMPONENT')
            modes = {'CANONICAL', 'UNRESOLVED'} if row['code'] in STATUTORY_CODES else {'CANONICAL', 'UNRESOLVED', 'INACTIVE'}
            if row['code'] in ('ACTUAL_OT', 'UNPAID_ABSENCE'):
                modes = {'CANONICAL'}
            if row['code'] == 'WORKBOOK_TOTALS':
                modes = {'REFERENCE'}
            if row['mode'] not in modes:
                raise SetupConfigurationError('SETUP_INVALID_COMPONENT_TREATMENT')

        from services.payroll_scope import resolve_employee_ptkp
        from services.payroll_bpjs import normalize as normalize_bpjs, BpjsError, RULE_VERSION as BPJS_VERSION, rules as bpjs_rules
        from services.payroll_pph21 import normalize as normalize_tax, Pph21Error, RULE_VERSION as TAX_VERSION, month as tax_month

        self.conn.execute('BEGIN IMMEDIATE')
        try:
            saved_count = 0
            created_at = datetime.now(timezone.utc).isoformat()
            project_default = self.latest(period)

            for emp_id in clean_ids:
                latest = self.latest_employee_policy(period, emp_id)
                new_version = (latest['version_no'] if latest else 0) + 1
                prev_id = latest['id'] if latest else None

                emp_incoming = deepcopy(incoming)
                if 'bpjs_policy' in emp_incoming:
                    if latest and latest.get('settings', {}).get('bpjs_policy', {}).get('health_extra_dependents'):
                        if not emp_incoming['bpjs_policy'].get('health_extra_dependents'):
                            emp_incoming['bpjs_policy']['health_extra_dependents'] = latest['settings']['bpjs_policy']['health_extra_dependents']
                            emp_incoming['bpjs_policy']['health_family_consent'] = latest['settings']['bpjs_policy'].get('health_family_consent', '')
                    proj_bpjs = project_default.get('settings', {}).get('bpjs_policy') if project_default else None
                    if proj_bpjs:
                        proj_part = proj_bpjs.get('participation') or {}
                        for field in ('minimum_wage', 'minimum_wage_region', 'minimum_wage_reference', 'company_registration_number', 'jkk_risk'):
                            if (not emp_incoming['bpjs_policy'].get(field) or emp_incoming['bpjs_policy'].get(field) == 'UNRESOLVED') and proj_bpjs.get(field) and proj_bpjs.get(field) != 'UNRESOLVED':
                                emp_incoming['bpjs_policy'][field] = proj_bpjs[field]
                        part = emp_incoming['bpjs_policy'].setdefault('participation', {})
                        for prog in PROGRAMS:
                            if proj_part.get(prog) == 'INACTIVE':
                                part[prog] = 'INACTIVE'
                            elif part.get(prog) in (None, 'UNRESOLVED'):
                                part[prog] = 'ACTIVE'
                    part = emp_incoming['bpjs_policy'].get('participation', {})
                    if any(v == 'INACTIVE' for v in part.values()) and not emp_incoming['bpjs_policy'].get('nonparticipation_reason', '').strip():
                        emp_incoming['bpjs_policy']['nonparticipation_reason'] = 'Tidak dicover oleh kebijakan Project'
                    try:
                        emp_incoming = {**emp_incoming, 'bpjs_policy': normalize_bpjs(emp_incoming['bpjs_policy'], employee=True),
                                        'bpjs_rule_reference': BPJS_VERSION}
                        bpjs_rules(emp_incoming['bpjs_period'], emp_incoming['bpjs_policy']['jkk_risk'])
                    except BpjsError as exc:
                        raise SetupConfigurationError(str(exc)) from exc

                if 'pph21_policy' in emp_incoming:
                    prev_tax = latest.get('settings', {}).get('pph21_policy', {}) if latest else {}
                    for tax_personal_key in (
                        'same_month_gross', 'same_month_tax', 'same_month_pension', 'same_month_donation',
                        'ytd_gross', 'ytd_pension', 'ytd_donation', 'ytd_tax', 'ytd_reference', 'daily_payments',
                    ):
                        if prev_tax.get(tax_personal_key) not in (None, '', '0', []):
                            emp_incoming['pph21_policy'][tax_personal_key] = prev_tax[tax_personal_key]
                    user_ptkp = (emp_incoming['pph21_policy'].get('ptkp') or '').strip().upper()
                    if not user_ptkp or user_ptkp in ('AUTO', 'OTOMATIS', 'SESUAI DATA PTKP MASING-MASING EMPLOYEE (OTOMATIS)'):
                        resolved_ptkp = resolve_employee_ptkp(self.conn, tenant_id=self.tenant_id, employee_id=emp_id, period=period)
                        emp_incoming['pph21_policy']['ptkp'] = resolved_ptkp
                    try:
                        emp_incoming = {**emp_incoming, 'pph21_policy': normalize_tax(emp_incoming['pph21_policy'], employee=True),
                                        'tax_rule_reference': TAX_VERSION}
                        tax_month(emp_incoming['tax_period'])
                    except Pph21Error as exc:
                        raise SetupConfigurationError(str(exc)) from exc

                emp_components = deepcopy(components)
                if 'bpjs_policy' in emp_incoming:
                    emp_components = [{**row, 'mode': 'CANONICAL', 'reference': emp_incoming['bpjs_policy']['rule_version']}
                                      if CATALOGUE[row['code']].source == 'bpjs' else row for row in emp_components]
                if 'pph21_policy' in emp_incoming:
                    emp_components = [{**row, 'mode': 'CANONICAL', 'reference': emp_incoming['pph21_policy']['rule_version']}
                                      if CATALOGUE[row['code']].source == 'tax' else row for row in emp_components]

                normalized = {
                    'period': period, 'expected_version': latest['version_no'] if latest else 0,
                    'settings': emp_incoming, 'project_policy': policy,
                    'components': sorted(emp_components, key=lambda row: row['code']),
                    'reason': reason.strip(),
                    'expected_project_version': project_default['version_no'] if project_default else 0
                }
                key_hash = hashlib.sha256(f"{request_key}:bulk:{emp_id}".encode()).hexdigest()
                payload_hash = digest({'actor_id': actor_id, 'site_id': self.site_id, 'employee_id': emp_id, 'payload': normalized})
                fingerprint = latest['source_fingerprint'] if latest else f'policy:{self.tenant_id}:{self.site_id}:employee:{emp_id}:{period}'
                settings_to_store = {
                    **(latest['settings'] if latest else empty_policy_settings(period, (start, end))),
                    **emp_incoming, 'effective_from': start, 'effective_to': end, 'project_policy': policy
                }

                self.conn.execute('''INSERT INTO payroll_setup_employee_policy_revisions
                    (tenant_id,site_id,employee_id,period,version_no,previous_revision_id,source_fingerprint,
                     settings_json,components_json,rate_setups_json,reason,created_by_user_id,created_at,
                     request_key_hash,payload_hash)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                    (self.tenant_id, self.site_id, emp_id, period, new_version,
                     prev_id, fingerprint, dump(settings_to_store), dump(normalized['components']),
                     dump([]), reason.strip(), actor_id, created_at, key_hash, payload_hash))
                saved_count += 1

            self.conn.commit()
            return saved_count
        except Exception:
            self.conn.rollback()
            raise

    @staticmethod
    def list_review_drafts(conn, tenant_id, period, site_id=None):
        """Read Project and Employee policy drafts for a period and optional Site."""
        from services.payroll_bpjs import contract as bpjs_contract, finance_membership
        period_dates(period)
        conn.row_factory = sqlite3.Row
        site_filter = ' AND r.site_id=?' if site_id is not None else ''
        params = (int(tenant_id), period, int(site_id)) if site_id is not None else (int(tenant_id), period)
        project_rows = conn.execute('''SELECT r.*,s.name AS site_name FROM payroll_setup_configuration_revisions r
            JOIN sites s ON s.id=r.site_id AND s.tenant_id=r.tenant_id
            WHERE r.tenant_id=? AND r.period=?''' + site_filter + '''
              AND r.version_no=(SELECT MAX(latest.version_no) FROM payroll_setup_configuration_revisions latest
                  WHERE latest.tenant_id=r.tenant_id AND latest.site_id=r.site_id AND latest.period=r.period)
            ORDER BY s.name,s.id''', params).fetchall()
        employee_rows = []
        if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='payroll_setup_employee_policy_revisions'").fetchone():
            employee_rows = conn.execute('''SELECT r.*,s.name AS site_name,e.name AS employee_name
                FROM payroll_setup_employee_policy_revisions r
                JOIN sites s ON s.id=r.site_id AND s.tenant_id=r.tenant_id
                JOIN employees e ON e.id=r.employee_id AND e.tenant_id=r.tenant_id
                WHERE r.tenant_id=? AND r.period=?''' + site_filter + '''
                  AND r.version_no=(SELECT MAX(latest.version_no) FROM payroll_setup_employee_policy_revisions latest
                      WHERE latest.tenant_id=r.tenant_id AND latest.site_id=r.site_id
                        AND latest.employee_id=r.employee_id AND latest.period=r.period)
                ORDER BY s.name,s.id,e.name,e.id''', params).fetchall()

        def project_row(row, scope, employee_id=None, employee_name=None):
            service = SetupConfigurationService(conn, tenant_id, row['site_id'],
                {'tenant_id': int(tenant_id), 'site_id': row['site_id'], 'fingerprint': row['source_fingerprint']})
            saved = service._read(row)
            settings = saved['settings']
            components = [{
                'code': component['code'],
                'name': CATALOGUE[component['code']].name,
                'mode': component['mode'],
                'reference': component['reference'],
            } for component in saved['components']]
            programs = []
            for program in settings['bpjs_programs']:
                fields = ('employer_rate_percent','employee_rate_percent','wage_basis','minimum_base','cap_mode','rule_reference')
                unresolved = any(program[key] in ('', 'UNRESOLVED') for key in fields)
                if program['program'] == 'JKK' and not program['risk_class']:
                    unresolved = True
                programs.append({'program': program['program'], 'status': 'OPEN' if unresolved else 'REVIEW'})
            return {
                'id': saved['id'], 'scope': scope, 'site_id': row['site_id'], 'site_name': row['site_name'],
                'employee_id': employee_id, 'employee_name': employee_name,
                'period': period, 'effective_from': settings['effective_from'], 'effective_to': settings['effective_to'],
                'version_no': saved['version_no'], 'state': saved['state'],
                'rate_setup_count': len(saved['rate_setups']),
                'employee_link_count': conn.execute('''SELECT COUNT(*) FROM payroll_setup_configuration_employee_links
                    WHERE tenant_id=? AND configuration_revision_id=?''', (int(tenant_id), saved['id'])).fetchone()[0]
                    if scope == 'PROJECT' else 0,
                'settings': {key: settings[key] for key in ('pay_date','rounding','absence_method','tax_method','tax_rule_reference','bpjs_rule_reference')},
                'project_policy': policy_with_evidence(settings.get('project_policy')),
                'project_policy_open_count': sum(
                    not settings.get('project_policy', {}).get(key) or
                    settings.get('project_policy', {}).get(key) != 'USER_CONFIRMED'
                    for key in ('project_schedule_status','corp_rate_status','daily_status','external_overtime_status')),
                'bpjs_programs': programs, 'components': components,
                'pph21_official': service._pph21_contract(settings, employee_id, True),
                'bpjs_official': bpjs_contract(settings['bpjs_policy'], settings['bpjs_period'],
                    employee=employee_id is not None, saved=True,
                    finance=finance_membership(conn, tenant_id, employee_id) if employee_id else None)
                    if settings.get('bpjs_policy') else None,
                'component_counts': {
                    'unresolved': sum(component['mode'] == 'UNRESOLVED' for component in components),
                    'canonical': sum(component['mode'] == 'CANONICAL' for component in components),
                    'reference': sum(component['mode'] == 'REFERENCE' for component in components),
                },
            }

        result = [project_row(row, 'PROJECT') for row in project_rows]
        result.extend(project_row(row, 'EMPLOYEE', row['employee_id'], row['employee_name']) for row in employee_rows)
        return sorted(result, key=lambda item: (
            item['site_name'].casefold(), item['scope'] != 'PROJECT', item['employee_name'] or ''))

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
        if not data['source_current']: pending.append('Sumber tarif berubah; tinjau dan simpan versi baru.')
        settings = data['settings']
        project_policy = policy_with_evidence(settings.get('project_policy'))
        for value_key, status_key, label in (
            ('project_schedule_days', 'project_schedule_status', 'Project Schedule'),
            ('corp_rate_formula', 'corp_rate_status', 'formula Corp Rate'),
            ('daily_treatment', 'daily_status', 'treatment Daily'),
            ('external_overtime_treatment', 'external_overtime_status', 'treatment lembur eksternal')):
            if not project_policy[value_key] or project_policy[value_key] == 'UNRESOLVED' or project_policy[status_key] != 'USER_CONFIRMED':
                pending.append('Verifikasi policy ' + label + ' untuk Project dan periode ini.')
        for rule, evidence in project_policy['evidence'].items():
            if evidence['classification'] in ('UNRESOLVED', 'COMPLIANCE_UNVERIFIED', 'DESIGN_DEFAULT'):
                pending.append('Bukti policy ' + rule + ' masih memerlukan review atau keputusan owner.')
        for key, label in (('pay_date','tanggal pembayaran'), ('rounding','pembulatan'), ('absence_method','perlakuan absen'),
                           ('tax_method','metode PPh21'), ('tax_rule_reference','referensi aturan PPh21'), ('bpjs_rule_reference','referensi aturan BPJS')):
            if settings[key] in ('', 'UNRESOLVED'): pending.append('Lengkapi ' + label + '.')
        for component in data['components']:
            if component['mode'] == 'UNRESOLVED' or (component['code'] in STATUTORY_CODES and not component['reference']):
                pending.append('Lengkapi sumber/perlakuan ' + CATALOGUE[component['code']].name + '.')
        if settings.get('bpjs_policy'):
            from services.payroll_bpjs import contract as bpjs_contract
            pending.extend(bpjs_contract(settings['bpjs_policy'], settings['bpjs_period'], saved=True)['pending'])
        else:
            pending.append('Simpan setup BPJS resmi 2026; matriks legacy bukan parameter perhitungan.')
        pending.extend(self._pph21_contract(settings, saved=True)['pending'])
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

    def create_unresolved_review_draft(self, actor_id, period, request_key, reason):
        """Create a Site/period review shell without inventing rates or employee links."""
        self._scope()
        if not self.conn.execute('SELECT 1 FROM users WHERE id=? AND tenant_id=?', (actor_id,self.tenant_id)).fetchone():
            raise SetupConfigurationError('SETUP_ACTOR_SCOPE_DENIED',403)
        if not self.available(): raise SetupConfigurationError('SETUP_MIGRATION_REQUIRED',503)
        if self.conn.in_transaction: raise SetupConfigurationError('SETUP_TRANSACTION_OPEN',409)
        start,end=period_dates(period)
        fingerprint=self.source.get('fingerprint')
        if not isinstance(fingerprint,str) or not fingerprint.strip() or len(fingerprint)>200:
            raise SetupConfigurationError('SETUP_SOURCE_FINGERPRINT_REQUIRED')
        if not re.fullmatch(r'[A-Za-z0-9._:-]{8,200}',str(request_key)):
            raise SetupConfigurationError('SETUP_REQUEST_KEY_REQUIRED')
        if not isinstance(reason,str) or not 1<=len(reason.strip())<=1000:
            raise SetupConfigurationError('SETUP_REASON_REQUIRED')

        settings=dict(effective_from=start,effective_to=end,pay_date='',tax_period=period,bpjs_period=period,
            rounding='UNRESOLVED',absence_method='UNRESOLVED',tax_method='UNRESOLVED',
            tax_rule_reference='',bpjs_rule_reference='',bpjs_programs=program_defaults())
        components=[]
        for code in sorted(OTHER_CODES):
            if code in ('ACTUAL_OT','UNPAID_ABSENCE'):
                mode='CANONICAL'; reference='Use approved/locked operational time source; policy treatment remains under review.'
            elif code=='WORKBOOK_TOTALS':
                mode='REFERENCE'; reference='Workbook total is reference evidence only; do not use as Payroll input.'
            else:
                mode='UNRESOLVED'; reference='Awaiting owner verification.'
            components.append(dict(code=code,mode=mode,reference=reference))

        normalized=dict(period=period,source_fingerprint=fingerprint,settings=settings,
            components=components,rate_setups=[],reason=reason.strip())
        key_hash=hashlib.sha256(request_key.encode()).hexdigest()
        payload_hash=digest({'actor_id':actor_id,'site_id':self.site_id,'payload':normalized})
        self.conn.execute('BEGIN IMMEDIATE')
        try:
            receipt=self.conn.execute('SELECT * FROM payroll_setup_configuration_revisions WHERE tenant_id=? AND request_key_hash=?',
                (self.tenant_id,key_hash)).fetchone()
            if receipt:
                if receipt['payload_hash']!=payload_hash: raise SetupConfigurationError('SETUP_REQUEST_KEY_REUSED',409)
                result=self._read(receipt); self.conn.rollback(); return result
            latest=self.latest(period)
            version=(latest['version_no'] if latest else 0)+1
            now=datetime.now(timezone.utc).isoformat()
            cur=self.conn.execute('''INSERT INTO payroll_setup_configuration_revisions
                (tenant_id,site_id,period,version_no,previous_revision_id,source_fingerprint,settings_json,
                 components_json,rate_setups_json,reason,created_by_user_id,created_at,request_key_hash,payload_hash)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',
                (self.tenant_id,self.site_id,period,version,latest['id'] if latest else None,fingerprint,
                 dump(settings),dump(components),dump([]),reason.strip(),actor_id,now,key_hash,payload_hash))
            row=self.conn.execute('SELECT * FROM payroll_setup_configuration_revisions WHERE id=?',(cur.lastrowid,)).fetchone()
            self.conn.commit()
            return self._read(row)
        except Exception:
            self.conn.rollback(); raise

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
            if latest and 'project_policy' in latest['settings']:
                settings = {**settings, 'project_policy': latest['settings']['project_policy']}
            if latest and 'bpjs_policy' in latest['settings']:
                # Source-rate compatibility saves do not own statutory BPJS.
                settings.update({key: latest['settings'][key] for key in ('bpjs_policy','bpjs_period','bpjs_rule_reference')})
            if latest and 'pph21_policy' in latest['settings']:
                settings.update({key: latest['settings'][key] for key in ('pph21_policy','tax_period','tax_method','tax_rule_reference')})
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
