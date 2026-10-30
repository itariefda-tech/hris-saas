"""GMI compensation domain foundation. Explicit installation; never legacy fallback.

Actors and component catalogue are trusted server dependencies, never request data.
No command commits a caller transaction. Public commands require a clean connection.
"""
from dataclasses import asdict
from datetime import date, datetime, timezone, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
import hashlib
import json
import re
import sqlite3
import uuid

from services.payroll_components import PayrollComponent, proposed_gmi_components
from services.approval_routing.foundation import ApprovalRoutingService, ApprovalRoutingError, material_checksum

MIGRATION = Path(__file__).resolve().parents[1] / 'migrations/20261005_payroll_compensation_employee_rates.sql'
PREFIX = 'payroll_compensation_'
VERSION = 'compensation.resolution.v1'


def compensation_rate_components():
    """Rate references stored in Compensation without treating them as payable lines."""
    return (
        PayrollComponent('OVERTIME_HOURLY_RATE', 'Overtime Rate per Jam', 'INFORMATION_ONLY',
                         'compensation_rate', 'Payroll Existing Profile / Overtime Rate per Jam',
                         ('GMI-POL-03',)),
        PayrollComponent('OVERTIME_DUTY_RATE', 'Overtime Rate per Duty', 'INFORMATION_ONLY',
                         'compensation_rate', 'Payroll Existing Profile / Overtime Rate per Duty',
                         ('GMI-POL-03',)),
    )


class CompensationError(ValueError):
    def __init__(self, code, status=409):
        self.code, self.http_status = code, status
        super().__init__(code)


def now():
    return datetime.now(timezone.utc).isoformat()


def dump(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=True)


def iso(value):
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise CompensationError('COMPENSATION_INVALID_DATE', 422)
    return value


def decimal_value(value):
    if isinstance(value, (bool, float)) or not re.fullmatch(r'-?\d{1,24}(\.\d{1,12})?', str(value)):
        raise CompensationError('COMPENSATION_INVALID_AMOUNT', 422)
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise CompensationError('COMPENSATION_INVALID_AMOUNT', 422) from exc
    if not number.is_finite():
        raise CompensationError('COMPENSATION_INVALID_AMOUNT', 422)
    return '0' if not number else format(number.normalize(), 'f')


def install_schema(conn):
    """Explicit schema installation/upgrade. Existing record IDs and sealed material are preserved."""
    if conn.in_transaction:
        raise CompensationError('COMPENSATION_MIGRATION_TRANSACTION_OPEN')
    existing = conn.execute("SELECT sql FROM sqlite_master WHERE name='payroll_compensation_records'").fetchone()
    upgrading = bool(existing and 'EMPLOYEE_RATE' not in existing[0])
    previous_fk = conn.execute('PRAGMA foreign_keys').fetchone()[0]
    previous_alter = conn.execute('PRAGMA legacy_alter_table').fetchone()[0]
    if upgrading:
        legacy=sqlite3.connect(':memory:')
        try:
            legacy.executescript((MIGRATION.parent/'20260926_payroll_compensation_batch2.sql').read_text(encoding='utf-8'))
            original=legacy.execute("SELECT sql FROM sqlite_master WHERE name='payroll_compensation_records'").fetchone()[0]
            if re.sub(r'\s+','',existing[0])!=re.sub(r'\s+','',original):
                raise CompensationError('COMPENSATION_SCHEMA_DRIFT')
        finally:
            legacy.close()
        if conn.execute('PRAGMA foreign_key_check').fetchall():
            raise CompensationError('COMPENSATION_MIGRATION_FOREIGN_KEYS')
    statements, buffer = [], ''
    for line in MIGRATION.read_text(encoding='utf-8').splitlines(True):
        buffer += line
        if sqlite3.complete_statement(buffer):
            statements.append(buffer)
            buffer = ''
    if buffer.strip():
        raise CompensationError('COMPENSATION_MIGRATION_INCOMPLETE')
    try:
        if upgrading:
            conn.execute('PRAGMA foreign_keys=OFF')
            conn.execute('PRAGMA legacy_alter_table=ON')
        else:
            conn.execute('PRAGMA foreign_keys=ON')
        conn.execute('BEGIN IMMEDIATE')
        if upgrading:
            original_objects=[r[0] for r in conn.execute("SELECT sql FROM sqlite_master WHERE tbl_name='payroll_compensation_records' AND type IN ('index','trigger') AND sql IS NOT NULL")]
            before = [tuple(r) for r in conn.execute('SELECT * FROM payroll_compensation_records ORDER BY id')]
            # Preserve IDs, sealed revisions and all referring tables. Only widen record type.
            definition = statements[0].replace('payroll_compensation_records', 'payroll_compensation_records_upgrade', 1)
            conn.execute(definition)
            conn.execute('INSERT INTO payroll_compensation_records_upgrade SELECT * FROM payroll_compensation_records')
            conn.execute('DROP TABLE payroll_compensation_records')
            conn.execute('ALTER TABLE payroll_compensation_records_upgrade RENAME TO payroll_compensation_records')
            for trigger in ('trg_comp_line_baseline','trg_comp_edge_valid','trg_comp_approval_overlap'):
                conn.execute('DROP TRIGGER IF EXISTS '+trigger)
            original_objects=[sql for sql in original_objects if 'trg_comp_record_scope' not in sql]
            if before != [tuple(r) for r in conn.execute('SELECT * FROM payroll_compensation_records ORDER BY id')]:
                raise CompensationError('COMPENSATION_MIGRATION_DATA_CHANGED')
            for sql in original_objects: conn.execute(sql)
        for statement in statements:
            conn.execute(statement)
        # Verify actual table shape against the same SQL in a disposable schema.
        expected = sqlite3.connect(':memory:')
        try:
            expected.executescript(MIGRATION.read_text(encoding='utf-8'))
            for (table,) in expected.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'payroll_compensation_%'"):
                actual = [tuple(r) for r in conn.execute(f'PRAGMA table_info({table})')]
                if actual != list(expected.execute(f'PRAGMA table_info({table})')):
                    raise CompensationError('COMPENSATION_SCHEMA_DRIFT')
                if [tuple(r) for r in conn.execute(f'PRAGMA foreign_key_list({table})')] != list(expected.execute(f'PRAGMA foreign_key_list({table})')):
                    raise CompensationError('COMPENSATION_SCHEMA_DRIFT')
            for kind, name, sql in expected.execute("SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL AND type IN ('index','trigger')"):
                row = conn.execute('SELECT sql FROM sqlite_master WHERE type=? AND name=?', (kind, name)).fetchone()
                if not row or re.sub(r'\s+', '', row[0]) != re.sub(r'\s+', '', sql):
                    raise CompensationError('COMPENSATION_SCHEMA_DRIFT')
        finally:
            expected.close()
        if conn.execute('PRAGMA foreign_key_check').fetchall():
            raise CompensationError('COMPENSATION_MIGRATION_FOREIGN_KEYS')
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        if upgrading:
            conn.execute('PRAGMA legacy_alter_table=' + str(previous_alter))
            conn.execute('PRAGMA foreign_keys=' + str(previous_fk))


class CompensationService:
    def __init__(self, conn, tenant_id, *, enabled=False, components=None, routing_enabled=None):
        self.conn, self.tenant_id, self.enabled = conn, int(tenant_id), enabled
        self.conn.row_factory = sqlite3.Row
        self.components = {c.code: c for c in (components if components is not None else (*proposed_gmi_components(), *compensation_rate_components()))}
        self.routing = ApprovalRoutingService(conn, self.tenant_id, feature_enabled=enabled if routing_enabled is None else routing_enabled)

    def _actor(self, actor, permission):
        user = self.routing._actor(actor)
        for key in ('view_payroll', permission):
            self.routing._require_permission(user, key)
        return user

    def _scope(self, actor, row, *, allow_missing_position=False):
        allow_missing_position = allow_missing_position or row.get('record_type')=='EMPLOYEE_RATE' and row['position_id'] is None
        site = self.conn.execute('SELECT * FROM sites WHERE id=? AND tenant_id=?', (row['site_id'], self.tenant_id)).fetchone()
        position = self.conn.execute('SELECT id FROM positions WHERE id=? AND tenant_id=? AND deleted_at IS NULL', (row['position_id'], self.tenant_id)).fetchone()
        if not site or (not position and not (allow_missing_position and row['position_id'] is None)):
            raise CompensationError('COMPENSATION_SCOPE_DENIED', 404)
        if actor.get('site_id') is not None and int(actor['site_id']) != site['id']:
            raise CompensationError('COMPENSATION_SCOPE_DENIED', 404)
        if actor.get('client_id') is not None and int(actor['client_id']) != site['client_id']:
            raise CompensationError('COMPENSATION_SCOPE_DENIED', 404)
        if row['employee_id'] is not None and not self.conn.execute('SELECT 1 FROM employees WHERE id=? AND tenant_id=?', (row['employee_id'], self.tenant_id)).fetchone():
            raise CompensationError('COMPENSATION_SCOPE_DENIED', 404)
        return dict(site)

    def load(self, revision_id):
        row = self.conn.execute('''SELECT v.*,r.record_type,r.site_id,r.position_id,r.employee_id,r.record_key
            FROM payroll_compensation_revisions v JOIN payroll_compensation_records r ON r.id=v.record_id AND r.tenant_id=v.tenant_id
            WHERE v.id=? AND v.tenant_id=?''', (revision_id, self.tenant_id)).fetchone()
        if not row:
            raise CompensationError('COMPENSATION_NOT_FOUND', 404)
        return dict(row)

    def lines(self, revision_id):
        return [dict(r) for r in self.conn.execute('SELECT * FROM payroll_compensation_lines WHERE revision_id=? AND tenant_id=? ORDER BY component_code', (revision_id, self.tenant_id))]

    def material(self, row):
        fields = ('revision_key','record_key','record_type','site_id','position_id','employee_id','effective_from','effective_to','policy_version','reason','source_manifest_json','previous_revision_id')
        lines = self.lines(row['id'])
        return {'version': 'compensation.material.v1', **{k: row[k] for k in fields},
                'lines': [{k: l[k] for k in ('id','component_code','component_version','component_snapshot_json','value_decimal','currency','unit','baseline_line_id')} for l in lines],
                'contributors': [tuple(r) for r in self.conn.execute('SELECT user_id,contribution FROM payroll_compensation_revision_actors WHERE revision_id=? ORDER BY user_id,contribution', (row['id'],))],
                'supersessions': [tuple(r) for r in self.conn.execute('SELECT s.new_line_id,s.old_line_id,s.cutover_date,s.reason FROM payroll_compensation_supersessions s JOIN payroll_compensation_lines l ON l.id=s.new_line_id WHERE l.revision_id=? ORDER BY s.new_line_id,s.old_line_id', (row['id'],))]}

    def _event(self, row, actor_id, event):
        self.conn.execute('''INSERT INTO payroll_compensation_events
          (event_key,tenant_id,record_id,revision_id,event_type,actor_user_id,state_revision_before,state_revision_after,evidence_json,created_at)
          VALUES (?,?,?,?,?,?,?,?,?,?)''', (uuid.uuid4().hex,self.tenant_id,row['record_id'],row['id'],event,actor_id,max(0,row['state_revision']-1),row['state_revision'],dump({'material_hash': row['material_hash']}),now()))

    def _result(self, row):
        task = self.routing.repository.task(self.conn.execute('SELECT task_key FROM approval_instances WHERE id=?', (row['approval_instance_id'],)).fetchone()[0]) if row['approval_instance_id'] else None
        return {'revision_id': row['id'], 'revision_key': row['revision_key'], 'version_no': row['version_no'], 'state_revision': row['state_revision'], 'status': row['status'], 'material_hash': row['material_hash'], 'task_key': task['task_key'] if task else None, 'routing_revision': task['revision'] if task else None}

    def _command(self, actor, permission, key, operation, resource, payload, action):
        if not self.enabled:
            raise CompensationError('COMPENSATION_FEATURE_DISABLED', 404)
        if self.conn.in_transaction:
            raise CompensationError('COMPENSATION_TRANSACTION_OPEN')
        if not re.fullmatch(r'[A-Za-z0-9._:-]{8,200}', str(key)):
            raise CompensationError('COMPENSATION_INVALID_REQUEST_KEY', 422)
        self.conn.execute('BEGIN IMMEDIATE')
        try:
            user = self._actor(actor, permission)
            if operation in ('APPROVE', 'REJECT'):
                self.routing._require_permission(user, 'approval.routine.decide')
            if resource != 'new':
                self._scope(actor, self.load(int(resource)))
            kh = hashlib.sha256(key.encode()).hexdigest()
            ph = material_checksum({'actor':user.user_id,'operation':operation,'resource':resource,'payload':payload})
            receipt = self.conn.execute('SELECT * FROM payroll_compensation_commands WHERE tenant_id=? AND request_key_hash=?', (self.tenant_id,kh)).fetchone()
            if receipt:
                if receipt['payload_hash'] != ph or receipt['actor_user_id'] != user.user_id:
                    raise CompensationError('IDEMPOTENCY_KEY_REUSED')
                result = json.loads(receipt['result_reference_json'])
                self._scope(actor,self.load(result['revision_id']))
            else:
                result = action(user, kh)
                self.conn.execute('''INSERT INTO payroll_compensation_commands
                  (tenant_id,actor_user_id,request_key_hash,operation,resource_key,payload_hash,outcome_code,response_status,result_reference_json,created_at)
                  VALUES (?,?,?,?,?,?,'OK',200,?,?)''', (self.tenant_id,user.user_id,kh,operation,resource,ph,dump(result),now()))
            self.conn.commit()
            return result
        except Exception:
            self.conn.rollback()
            raise

    def create(self, actor, payload, request_key, *, previous_id=None, expected_revision=None):
        # Normalize semantically equivalent amounts before idempotency hashing.
        clean = dict(payload)
        clean['lines'] = [dict(l, value_decimal=decimal_value(l['value_decimal'])) for l in payload.get('lines', [])]
        clean['lines'].sort(key=lambda l:l['component_code'])
        def action(user, _key):
            old = self.load(previous_id) if previous_id else None
            if old:
                if old['state_revision'] != expected_revision:
                    raise CompensationError('COMPENSATION_STALE_REVISION')
                for k in ('record_type','site_id','position_id','employee_id'):
                    if clean.get(k) != old[k]:
                        raise CompensationError('COMPENSATION_SCOPE_IMMUTABLE')
                if old['status'] in ('DRAFT','PENDING_APPROVAL'):
                    self._cancel(old, actor, user.user_id, 'REVISION_REPLACED')
            self._scope(actor, clean)
            if clean['record_type'] not in ('SITE_POSITION_RATE','EMPLOYEE_EXCEPTION','EMPLOYEE_RATE') or (clean.get('employee_id') is None) != (clean['record_type']=='SITE_POSITION_RATE'):
                raise CompensationError('COMPENSATION_INVALID_TYPE',422)
            start = iso(clean['effective_from']); end = iso(clean['effective_to']) if clean.get('effective_to') else None
            if clean['record_type']=='EMPLOYEE_RATE' and clean['position_id'] is None and any(l['component_code']=='POSITION_ALLOWANCE' for l in clean['lines']):
                raise CompensationError('COMPENSATION_POSITION_ALLOWANCE_REQUIRES_POSITION',422)
            if clean['record_type']=='EMPLOYEE_RATE' and not self.conn.execute("SELECT 1 FROM assignments WHERE tenant_id=? AND employee_id=? AND site_id=? AND status IN ('ACTIVE','ENDED') AND start_date<=? AND (end_date IS NULL OR end_date>=?)",(self.tenant_id,clean['employee_id'],clean['site_id'],end or start,start)).fetchone():
                raise CompensationError('COMPENSATION_EMPLOYEE_ASSIGNMENT_REQUIRED',422)
            if end and end < start or not clean.get('reason') or not clean.get('policy_version') or not clean['lines']:
                raise CompensationError('COMPENSATION_INVALID_PAYLOAD',422)
            if old:
                record_id = old['record_id']
            else:
                record_id = self.conn.execute('''INSERT INTO payroll_compensation_records(record_key,tenant_id,record_type,site_id,position_id,employee_id,created_by_user_id,created_at) VALUES (?,?,?,?,?,?,?,?)''', (uuid.uuid4().hex,self.tenant_id,clean['record_type'],clean['site_id'],clean['position_id'],clean.get('employee_id'),user.user_id,now())).lastrowid
            version = self.conn.execute('SELECT COALESCE(MAX(version_no),0)+1 FROM payroll_compensation_revisions WHERE record_id=?',(record_id,)).fetchone()[0]
            rid = self.conn.execute('''INSERT INTO payroll_compensation_revisions
              (revision_key,tenant_id,record_id,version_no,status,effective_from,effective_to,policy_version,reason,source_manifest_json,previous_revision_id,created_by_user_id,created_at)
              VALUES (?,?,?,?,'DRAFT',?,?,?,?,?,?,?,?)''',(uuid.uuid4().hex,self.tenant_id,record_id,version,start,end,clean['policy_version'],clean['reason'],dump(clean.get('source_references',[])),previous_id,user.user_id,now())).lastrowid
            for l in clean['lines']:
                component = self.components.get(l['component_code'])
                if not component:
                    raise CompensationError('COMPENSATION_UNKNOWN_COMPONENT',422)
                if not l.get('currency') or not l.get('unit'):
                    raise CompensationError('COMPENSATION_UNIT_REQUIRED',422)
                line_id = self.conn.execute('''INSERT INTO payroll_compensation_lines(tenant_id,revision_id,component_code,component_version,component_snapshot_json,value_decimal,currency,unit,baseline_line_id) VALUES (?,?,?,?,?,?,?,?,?)''',(self.tenant_id,rid,component.code,component.policy_version or 'PROPOSED',dump(asdict(component)),l['value_decimal'],l['currency'],l['unit'],l.get('baseline_line_id'))).lastrowid
                for old_line in l.get('supersedes',[]):
                    self.conn.execute('INSERT INTO payroll_compensation_supersessions(tenant_id,new_line_id,old_line_id,cutover_date,reason) VALUES (?,?,?,?,?)',(self.tenant_id,line_id,int(old_line),start,clean['reason']))
            if old:
                self.conn.execute('''INSERT INTO payroll_compensation_revision_actors(tenant_id,revision_id,user_id,contribution,contributed_at)
                  SELECT tenant_id,?,user_id,contribution,contributed_at FROM payroll_compensation_revision_actors WHERE revision_id=?''',(rid,old['id']))
            self.conn.execute('INSERT OR IGNORE INTO payroll_compensation_revision_actors(tenant_id,revision_id,user_id,contribution,contributed_at) VALUES (?,?,?,?,?)',(self.tenant_id,rid,user.user_id,'EDIT' if old else 'CREATE',now()))
            row = self.load(rid)
            self.conn.execute('UPDATE payroll_compensation_revisions SET material_hash=?,sealed_at=? WHERE id=?',(material_checksum(self.material(row)),now(),rid))
            row = self.load(rid); self._event(row,user.user_id,'CREATED')
            return self._result(row)
        return self._command(actor,'manage_payroll',request_key,'REVISE' if previous_id else 'CREATE',str(previous_id) if previous_id else 'new',{'payload':clean,'expected_revision':expected_revision},action)

    def _cancel(self, row, actor, user_id, reason):
        if row['status'] not in ('DRAFT','PENDING_APPROVAL'):
            raise CompensationError('COMPENSATION_NOT_EDITABLE')
        if row['approval_instance_id']:
            task = self._result(row)
            self.routing.invalidate(task['task_key'],expected_routing_revision=task['routing_revision'],reason_code=reason,actor=actor)
        self.conn.execute("UPDATE payroll_compensation_revisions SET status='CANCELLED',state_revision=state_revision+1 WHERE id=? AND state_revision=?",(row['id'],row['state_revision']))
        self._event(self.load(row['id']),user_id,reason)

    def cancel(self, actor, rid, expected_revision, request_key):
        def action(user,_key):
            row=self.load(rid)
            if row['state_revision']!=expected_revision: raise CompensationError('COMPENSATION_STALE_REVISION')
            self._cancel(row,actor,user.user_id,'CANCELLED')
            return self._result(self.load(rid))
        return self._command(actor,'manage_payroll',request_key,'CANCEL',str(rid),{'expected_revision':expected_revision},action)

    def candidates(self, *, site_ids=None, position_ids=None, employee_id=None):
        clause=''; params=[self.tenant_id]
        for column,values in (('site_id',site_ids),('position_id',position_ids)):
            if values is not None:
                if not values:
                    if column=='position_id':
                        clause+=" AND r.record_type='EMPLOYEE_RATE'";continue
                    return []
                clause+=' AND (' + ("r.record_type='EMPLOYEE_RATE' OR " if column=='position_id' else '') + 'r.'+column+' IN ('+','.join('?' for _ in values)+'))'
                params.extend(sorted(values))
        if employee_id is not None:
            clause+=' AND (r.employee_id IS NULL OR r.employee_id=?)';params.append(employee_id)
        return [dict(r) for r in self.conn.execute('''SELECT l.*,v.effective_from,v.effective_to,v.status,v.sealed_at,v.material_hash,v.policy_version,
          r.record_type,r.site_id,r.position_id,r.employee_id,v.approval_instance_id FROM payroll_compensation_lines l
          JOIN payroll_compensation_revisions v ON v.id=l.revision_id AND v.tenant_id=l.tenant_id
          JOIN payroll_compensation_records r ON r.id=v.record_id AND r.tenant_id=v.tenant_id WHERE v.tenant_id=? AND v.status='APPROVED' '''+clause,params)]

    def effective_end(self, line):
        cuts=[r[0] for r in self.conn.execute('''SELECT s.cutover_date FROM payroll_compensation_supersessions s JOIN payroll_compensation_lines l ON l.id=s.new_line_id JOIN payroll_compensation_revisions v ON v.id=l.revision_id WHERE s.old_line_id=? AND v.status='APPROVED' ''',(line['id'],))]
        end=line['effective_to'] or '9999-12-31'
        return min([end]+[(date.fromisoformat(c)-timedelta(days=1)).isoformat() for c in cuts])

    def _validate(self,row):
        if not row['sealed_at'] or row['material_hash']!=material_checksum(self.material(row)):
            raise CompensationError('COMPENSATION_MATERIAL_STALE')
        candidates=self.candidates(site_ids={row['site_id']},position_ids={row['position_id']},employee_id=row['employee_id'])
        for line in self.lines(row['id']):
            c=self.components.get(line['component_code'])
            if not c or c.activation_errors() or dump(asdict(c))!=line['component_snapshot_json'] or c.policy_version!=row['policy_version']:
                raise CompensationError('COMPENSATION_METADATA_REQUIRED')
            # Unit/currency/sign policy is deliberately bounded to accepted fixed IDR rates.
            if line['currency']!='IDR' or line['unit']!='MONTHLY' or Decimal(line['value_decimal'])<=0:
                raise CompensationError('COMPENSATION_TREATMENT_POLICY_REQUIRED')
            if c.effective_from>row['effective_from'] or (c.effective_to and (row['effective_to'] is None or row['effective_to']>c.effective_to)):
                raise CompensationError('COMPENSATION_METADATA_REQUIRED')
            baseline=next((x for x in candidates if x['id']==line['baseline_line_id']),None)
            if row['record_type']=='EMPLOYEE_EXCEPTION':
                if not baseline or baseline['record_type']!='SITE_POSITION_RATE' or any(baseline[k]!=row[k] for k in ('site_id','position_id')) or any(baseline[k]!=line[k] for k in ('component_code','currency','unit')) or baseline['effective_from']>row['effective_from'] or self.effective_end(baseline)<(row['effective_to'] or '9999-12-31'):
                    raise CompensationError('COMPENSATION_EXCEPTION_BASELINE_MISMATCH')
            elif line['baseline_line_id'] is not None:
                raise CompensationError('COMPENSATION_INVALID_BASELINE')
            edges=[dict(r) for r in self.conn.execute('SELECT * FROM payroll_compensation_supersessions WHERE new_line_id=?',(line['id'],))]
            for edge in edges:
                old=next((x for x in candidates if x['id']==edge['old_line_id']),None)
                if not old or any(old[k]!=row[k] for k in (('record_type','site_id','employee_id') if row['record_type']=='EMPLOYEE_RATE' else ('record_type','site_id','position_id','employee_id'))) or old['component_code']!=line['component_code'] or old['effective_from']>row['effective_from'] or (old['effective_to'] or '9999-12-31')>(row['effective_to'] or '9999-12-31') or edge['cutover_date']!=row['effective_from']:
                    raise CompensationError('COMPENSATION_SUPERSESSION_INVALID')
            for old in candidates:
                if old['revision_id']==row['id'] or any(old[k]!=row[k] for k in (('record_type','site_id','employee_id') if row['record_type']=='EMPLOYEE_RATE' else ('record_type','site_id','position_id','employee_id'))) or old['component_code']!=line['component_code']: continue
                old_end=self.effective_end(old)
                if any(e['old_line_id']==old['id'] for e in edges):
                    old_end=min(old_end,(date.fromisoformat(row['effective_from'])-timedelta(days=1)).isoformat())
                if old['effective_from']<=(row['effective_to'] or '9999-12-31') and old_end>=row['effective_from']:
                    raise CompensationError('COMPENSATION_SOURCE_AMBIGUOUS')

    def submit(self,actor,rid,expected_revision,request_key):
        def action(user,_key):
            row=self.load(rid)
            if row['state_revision']!=expected_revision or row['status']!='DRAFT': raise CompensationError('COMPENSATION_STALE_REVISION')
            self._validate(row)
            site=self._scope(actor,row)
            row=dict(row,status='PENDING_APPROVAL',state_revision=row['state_revision']+1)
            routed=self.routing.create_instance(approval_type='payroll_compensation_rate' if row['record_type'] in ('SITE_POSITION_RATE','EMPLOYEE_RATE') else 'payroll_compensation_exception',domain_reference=row['revision_key'],domain_status=row['status'],domain_revision=row['state_revision'],material_payload=self.material(row),on_date=row['effective_from'],actor=actor,requester_user_id=user.user_id,client_id=site['client_id'],site_id=row['site_id'])
            if not routed.get('routed') or routed.get('route_key')=='legacy_current': raise CompensationError('COMPENSATION_ROUTING_REQUIRED')
            task=routed['task']
            # Bind within submit transition, not a second revision transition.
            self.conn.execute("UPDATE payroll_compensation_revisions SET status='PENDING_APPROVAL',state_revision=state_revision+1,submitted_by_user_id=?,submitted_at=?,approval_instance_id=? WHERE id=?",(user.user_id,now(),task['id'],rid))
            row=self.load(rid); self._event(row,user.user_id,'SUBMITTED')
            return self._result(row)
        return self._command(actor,'manage_payroll',request_key,'SUBMIT',str(rid),{'expected_revision':expected_revision},action)

    def decide(self,actor,rid,expected_revision,expected_routing_revision,decision,request_key,reason_code=None):
        def action(user,kh):
            row=self.load(rid)
            if row['state_revision']!=expected_revision or row['status']!='PENDING_APPROVAL': raise CompensationError('COMPENSATION_STALE_REVISION')
            self.routing._require_permission(user,'approval.routine.decide')
            if user.user_id==row['submitted_by_user_id'] or self.conn.execute('SELECT 1 FROM payroll_compensation_revision_actors WHERE revision_id=? AND user_id=?',(rid,user.user_id)).fetchone():
                raise CompensationError('COMPENSATION_SELF_APPROVAL_DENIED',403)
            if self.conn.execute('''SELECT 1 FROM assignments a WHERE a.tenant_id=? AND (a.employee_user_id=? OR a.employee_id IN
              (SELECT employee_id FROM employee_account_provisionings WHERE user_id=? AND tenant_id=?)) AND a.site_id=? AND a.position_id=?
              AND a.status IN ('ACTIVE','ENDED') AND a.start_date<=? AND (a.end_date IS NULL OR a.end_date>=?)''',(self.tenant_id,user.user_id,user.user_id,self.tenant_id,row['site_id'],row['position_id'],row['effective_to'] or '9999-12-31',row['effective_from'])).fetchone():
                raise CompensationError('COMPENSATION_BENEFICIARY_CONFLICT',403)
            if row['employee_id'] is not None and self.conn.execute('''SELECT 1 FROM employee_account_provisionings WHERE user_id=? AND employee_id=? AND tenant_id=?
                UNION ALL SELECT 1 FROM assignments WHERE employee_user_id=? AND employee_id=? AND tenant_id=?''',(user.user_id,row['employee_id'],self.tenant_id,user.user_id,row['employee_id'],self.tenant_id)).fetchone():
                raise CompensationError('COMPENSATION_BENEFICIARY_CONFLICT',403)
            result=self._result(row); task=self.routing.repository.task(result['task_key'])
            site=self._scope(actor,row)
            policy=self.routing.resolve_policy(task['approval_type'],on_date=row['effective_from'],site_id=row['site_id'],client_id=site['client_id'])
            if not policy.get('resolved') or policy.get('id')!=task['policy_id']:
                raise CompensationError('COMPENSATION_ROUTING_REQUIRED')
            if task['material_checksum']!=material_checksum(self.material(row)): raise CompensationError('COMPENSATION_MATERIAL_STALE')
            # Re-resolve current explicit assignment, rather than trusting cached task assignee.
            step=next(s for s in task['steps'] if s['status']=='PENDING')
            assignment=self.conn.execute('SELECT * FROM approval_approver_assignments WHERE id=? AND tenant_id=?',(step['assignment_id'],self.tenant_id)).fetchone()
            today=date.today().isoformat()
            if not assignment or assignment['status']!='ACTIVE' or assignment['user_id']!=user.user_id or assignment['effective_from']>today or (assignment['effective_to'] and assignment['effective_to']<today): raise CompensationError('COMPENSATION_APPROVER_REQUIRED')
            resolved_assignment=self.routing._resolved_assignments(approval_type=task['approval_type'],scope_type=policy['scope_type'],scope_id=policy['scope_id'],step_type='ADMIN',on_date=row['effective_from'])['primary']
            if assignment['id']!=resolved_assignment['id']:
                raise CompensationError('COMPENSATION_APPROVER_REQUIRED')
            def command(conn,choice):
                if choice=='APPROVE': self._validate(self.load(rid))
                conn.execute('UPDATE payroll_compensation_revisions SET status=?,state_revision=state_revision+1,decided_by_user_id=?,decided_at=?,decision_reason=? WHERE id=? AND state_revision=?',('APPROVED' if choice=='APPROVE' else 'REJECTED',user.user_id,now(),reason_code,rid,expected_revision))
                updated=self.load(rid); self._event(updated,user.user_id,choice)
                return {'committed':True,'domain_status':updated['status'],'domain_revision':updated['state_revision'],'material_checksum':updated['material_hash']}
            self.routing.decide(result['task_key'],decision=decision,expected_routing_revision=expected_routing_revision,expected_domain_revision=expected_revision,request_key='comp:'+kh,actor=actor,reason_code=reason_code,domain_command=command)
            return self._result(self.load(rid))
        return self._command(actor,'approve_requests',request_key,decision,str(rid),{'expected_revision':expected_revision,'expected_routing_revision':expected_routing_revision,'reason_code':reason_code},action)

    def resolve(self, *, employee_id, earning_start, earning_end, component_codes, policy_version,
                actor_scope, expected_source_revision=None, rate_scope='LEGACY_POSITION'):
        """Read-only dated rate resolution, never authorizes money calculation."""
        if rate_scope not in ('LEGACY_POSITION','EMPLOYEE'):
            raise CompensationError('COMPENSATION_INVALID_RATE_SCOPE',422)
        start,end=date.fromisoformat(iso(earning_start)),date.fromisoformat(iso(earning_end))
        if end<start or (end-start).days>365 or not component_codes or len(set(component_codes))!=len(component_codes):
            raise CompensationError('COMPENSATION_INVALID_PERIOD_OR_COMPONENTS',422)
        if int(actor_scope.get('tenant_id') or 0)!=self.tenant_id or not self.conn.execute('SELECT 1 FROM employees WHERE id=? AND tenant_id=?',(employee_id,self.tenant_id)).fetchone():
            raise CompensationError('COMPENSATION_SCOPE_DENIED',404)
        assignments=[dict(r) for r in self.conn.execute("SELECT * FROM assignments WHERE employee_id=? AND tenant_id=? AND status IN ('ACTIVE','ENDED') AND start_date<=? AND (end_date IS NULL OR end_date>=?) ORDER BY id",(employee_id,self.tenant_id,earning_end,earning_start))]
        periods=[dict(r) for r in self.conn.execute("SELECT * FROM employee_employment_periods WHERE employee_id=? AND tenant_id=? AND status IN ('ACTIVE','ENDED') AND deleted_at IS NULL AND start_date<=? AND (end_date IS NULL OR end_date>=?) ORDER BY id",(employee_id,self.tenant_id,earning_end,earning_start))]
        for assignment in assignments:
            self._scope(actor_scope,assignment,allow_missing_position=True)
        if not assignments and (actor_scope.get('site_id') or actor_scope.get('client_id')):
            raise CompensationError('COMPENSATION_SCOPE_DENIED',404)
        sites={a['site_id'] for a in assignments}; positions={a['position_id'] for a in assignments if a['position_id'] is not None}
        candidates=[c for c in self.candidates(site_ids=sites,position_ids=positions,employee_id=employee_id) if c['component_code'] in component_codes and c['effective_from']<=earning_end and (c['effective_to'] or '9999-12-31')>=earning_start]
        candidates.sort(key=lambda c:c['id'])
        ends={c['id']:self.effective_end(c) for c in candidates}
        issues=[];slices=[];valid={};manifest=[]
        for c in candidates:
            try:
                row=self.load(c['revision_id'])
                component=self.components.get(c['component_code'])
                task=self.conn.execute('SELECT * FROM approval_instances WHERE id=? AND tenant_id=?',(c['approval_instance_id'],self.tenant_id)).fetchone()
                valid[c['id']]=bool(component and not component.activation_errors()
                    and dump(asdict(component))==c['component_snapshot_json'] and row['sealed_at']
                    and row['material_hash']==material_checksum(self.material(row))
                    and task and task['domain_reference']==row['revision_key']
                    and task['routing_status']=='COMPLETED' and task['domain_status']=='APPROVED'
                    and task['material_checksum']==row['material_hash'] and task['domain_revision']==row['state_revision'])
            except (CompensationError, ValueError):
                valid[c['id']]=False
            manifest.append({'id':c['id'],'hash':c['material_hash'],'end':ends[c['id']],'valid':valid[c['id']]})
        def issue(code,day,component=None):
            item={'reason_code':code,'date':day,'component_code':component,'owner':'payroll'}
            if item not in issues: issues.append(item)
        for n in range((end-start).days+1):
            day=(start+timedelta(days=n)).isoformat()
            episodes=[p for p in periods if p['start_date']<=day<=(p['end_date'] or '9999-12-31')]
            dated=[a for a in assignments if a['start_date']<=day<=(a['end_date'] or '9999-12-31')]
            if len(episodes)!=1 or len(dated)!=1:
                issue('COMPENSATION_ELIGIBILITY_POLICY_REQUIRED',day);continue
            assignment=dated[0]
            if assignment['position_id'] is None and rate_scope!='EMPLOYEE':
                issue('COMPENSATION_POSITION_REQUIRED',day);continue
            for code in sorted(component_codes):
                if assignment['position_id'] is None and code=='POSITION_ALLOWANCE':
                    issue('COMPENSATION_POSITION_REQUIRED',day,code);continue
                applicable=[c for c in candidates if c['component_code']==code and c['site_id']==assignment['site_id'] and (c['record_type']=='EMPLOYEE_RATE' and code!='POSITION_ALLOWANCE' or c['position_id']==assignment['position_id']) and c['effective_from']<=day<=ends[c['id']]]
                individual=[c for c in applicable if c['record_type']=='EMPLOYEE_RATE']
                if individual:
                    if len(individual)!=1 or any(c['record_type']=='EMPLOYEE_EXCEPTION' for c in applicable):
                        issue('COMPENSATION_SOURCE_AMBIGUOUS',day,code);continue
                    selected=individual[0]
                    if not valid[selected['id']] or selected['policy_version']!=policy_version:
                        issue('COMPENSATION_METADATA_REQUIRED',day,code);continue
                    slices.append({'date_from':day,'date_to':day,'assignment_id':assignment['id'],'employment_period_id':episodes[0]['id'],
                      'site_id':assignment['site_id'],'position_id':assignment['position_id'],'component_code':code,'source_kind':'EMPLOYEE_RATE',
                      'baseline_line_id':None,'exception_line_id':None,'source_revision_id':selected['revision_id'],
                      'rate_value':selected['value_decimal'],'currency':selected['currency'],'unit':selected['unit'],'approval_instance_id':selected['approval_instance_id'],
                      'selection_reason':'APPROVED_EMPLOYEE_RATE'})
                    continue
                if rate_scope=='EMPLOYEE':
                    issue('COMPENSATION_EMPLOYEE_RATE_MISSING',day,code);continue
                bases=[c for c in applicable if c['record_type']=='SITE_POSITION_RATE']
                exceptions=[c for c in applicable if c['record_type']=='EMPLOYEE_EXCEPTION']
                if len(bases)!=1 or len(exceptions)>1:
                    issue('COMPENSATION_SOURCE_AMBIGUOUS' if len(bases)>1 or len(exceptions)>1 else 'COMPENSATION_BASELINE_MISSING',day,code);continue
                selected=exceptions[0] if exceptions else bases[0]
                if exceptions and selected['baseline_line_id']!=bases[0]['id']:
                    issue('COMPENSATION_EXCEPTION_BASELINE_MISMATCH',day,code);continue
                if not valid[selected['id']] or not valid[bases[0]['id']] or selected['policy_version']!=policy_version:
                    issue('COMPENSATION_METADATA_REQUIRED',day,code);continue
                slices.append({'date_from':day,'date_to':day,'assignment_id':assignment['id'],'employment_period_id':episodes[0]['id'],
                  'site_id':assignment['site_id'],'position_id':assignment['position_id'],'component_code':code,'source_kind':selected['record_type'],
                  'baseline_line_id':bases[0]['id'],'exception_line_id':selected['id'] if exceptions else None,'source_revision_id':selected['revision_id'],
                  'rate_value':selected['value_decimal'],'currency':selected['currency'],'unit':selected['unit'],'approval_instance_id':selected['approval_instance_id'],
                  'selection_reason':'APPROVED_EMPLOYEE_EXCEPTION' if exceptions else 'APPROVED_SITE_POSITION_RATE'})
        fingerprint=material_checksum({'version':VERSION,'employee_id':employee_id,'tenant_id':self.tenant_id,'period':[earning_start,earning_end],
          'policy_version':policy_version,'rate_scope':rate_scope,'components':sorted(component_codes),'assignments':assignments,'episodes':periods,'sources':manifest,'issues':issues,'slices':slices})
        status='RESOLVED'
        if issues:
            status='AMBIGUOUS' if any('AMBIGUOUS' in i['reason_code'] for i in issues) else 'MISSING' if any('MISSING' in i['reason_code'] for i in issues) else 'POLICY_REQUIRED'
        if expected_source_revision is not None and fingerprint!=expected_source_revision: status='STALE'
        return {'contract_version':VERSION,'employee_id':employee_id,'tenant_id':self.tenant_id,'earning_start':earning_start,'earning_end':earning_end,
                'policy_version':policy_version,'rate_scope':rate_scope,'resolution_status':status,'issues':issues,'slices':slices,'source_revision':fingerprint,
                'evaluated_at':now(),'calculation_authorized':False}
