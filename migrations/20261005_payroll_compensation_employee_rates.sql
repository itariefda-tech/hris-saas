-- GMI compensation additive foundation; explicit migration only, no backfill.
CREATE TABLE IF NOT EXISTS payroll_compensation_records (
 id INTEGER PRIMARY KEY, record_key TEXT NOT NULL UNIQUE, tenant_id INTEGER NOT NULL REFERENCES tenants(id) ON DELETE RESTRICT,
 record_type TEXT NOT NULL CHECK(record_type IN ('SITE_POSITION_RATE','EMPLOYEE_EXCEPTION','EMPLOYEE_RATE')),
 site_id INTEGER NOT NULL REFERENCES sites(id) ON DELETE RESTRICT,
 position_id INTEGER REFERENCES positions(id) ON DELETE RESTRICT,
 employee_id INTEGER REFERENCES employees(id) ON DELETE RESTRICT,
 created_by_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE RESTRICT, created_at TEXT NOT NULL,
 UNIQUE(tenant_id,id), CHECK(record_type='EMPLOYEE_RATE' OR position_id IS NOT NULL), CHECK((record_type='SITE_POSITION_RATE' AND employee_id IS NULL) OR (record_type IN ('EMPLOYEE_EXCEPTION','EMPLOYEE_RATE') AND employee_id IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS payroll_compensation_revisions (
 id INTEGER PRIMARY KEY, revision_key TEXT NOT NULL UNIQUE, tenant_id INTEGER NOT NULL, record_id INTEGER NOT NULL,
 version_no INTEGER NOT NULL CHECK(version_no>0), state_revision INTEGER NOT NULL DEFAULT 1 CHECK(state_revision>0),
 status TEXT NOT NULL CHECK(status IN ('DRAFT','PENDING_APPROVAL','APPROVED','REJECTED','CANCELLED')),
 effective_from TEXT NOT NULL, effective_to TEXT, policy_version TEXT NOT NULL, material_hash TEXT, sealed_at TEXT,
 material_schema_version TEXT NOT NULL DEFAULT 'compensation.material.v1', reason TEXT NOT NULL, source_manifest_json TEXT NOT NULL,
 previous_revision_id INTEGER, created_by_user_id INTEGER NOT NULL REFERENCES users(id), created_at TEXT NOT NULL,
 submitted_by_user_id INTEGER REFERENCES users(id), submitted_at TEXT,
 decided_by_user_id INTEGER REFERENCES users(id), decided_at TEXT, decision_reason TEXT,
 approval_instance_id INTEGER REFERENCES approval_instances(id) ON DELETE RESTRICT,
 UNIQUE(record_id,version_no), UNIQUE(tenant_id,id),
 FOREIGN KEY(tenant_id,record_id) REFERENCES payroll_compensation_records(tenant_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(tenant_id,previous_revision_id) REFERENCES payroll_compensation_revisions(tenant_id,id) ON DELETE RESTRICT,
 CHECK(effective_to IS NULL OR effective_to>=effective_from),
 CHECK((sealed_at IS NULL AND material_hash IS NULL) OR (sealed_at IS NOT NULL AND length(material_hash)=64)),
 CHECK(status='DRAFT' OR sealed_at IS NOT NULL),
 CHECK(status!='APPROVED' OR (approval_instance_id IS NOT NULL AND decided_by_user_id IS NOT NULL AND decided_at IS NOT NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_compensation_open ON payroll_compensation_revisions(record_id) WHERE status IN ('DRAFT','PENDING_APPROVAL');
CREATE TABLE IF NOT EXISTS payroll_compensation_lines (
 id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, revision_id INTEGER NOT NULL, component_code TEXT NOT NULL,
 component_version TEXT NOT NULL, component_snapshot_json TEXT NOT NULL, value_decimal TEXT NOT NULL,
 currency TEXT NOT NULL, unit TEXT NOT NULL, baseline_line_id INTEGER,
 UNIQUE(revision_id,component_code), UNIQUE(tenant_id,id),
 FOREIGN KEY(tenant_id,revision_id) REFERENCES payroll_compensation_revisions(tenant_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(tenant_id,baseline_line_id) REFERENCES payroll_compensation_lines(tenant_id,id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS payroll_compensation_revision_actors (
 id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, revision_id INTEGER NOT NULL, user_id INTEGER NOT NULL REFERENCES users(id),
 contribution TEXT NOT NULL CHECK(contribution IN ('CREATE','EDIT')), contributed_at TEXT NOT NULL,
 UNIQUE(revision_id,user_id,contribution),
 FOREIGN KEY(tenant_id,revision_id) REFERENCES payroll_compensation_revisions(tenant_id,id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS payroll_compensation_supersessions (
 id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL, new_line_id INTEGER NOT NULL, old_line_id INTEGER NOT NULL,
 cutover_date TEXT NOT NULL, reason TEXT NOT NULL, UNIQUE(new_line_id,old_line_id), CHECK(new_line_id!=old_line_id),
 FOREIGN KEY(tenant_id,new_line_id) REFERENCES payroll_compensation_lines(tenant_id,id) ON DELETE RESTRICT,
 FOREIGN KEY(tenant_id,old_line_id) REFERENCES payroll_compensation_lines(tenant_id,id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS payroll_compensation_commands (
 id INTEGER PRIMARY KEY, tenant_id INTEGER NOT NULL REFERENCES tenants(id), actor_user_id INTEGER NOT NULL REFERENCES users(id),
 request_key_hash TEXT NOT NULL CHECK(length(request_key_hash)=64), operation TEXT NOT NULL, resource_key TEXT NOT NULL,
 payload_hash TEXT NOT NULL CHECK(length(payload_hash)=64), command_schema_version TEXT NOT NULL DEFAULT 'compensation.command.v1',
 outcome_code TEXT NOT NULL, response_status INTEGER NOT NULL, result_reference_json TEXT NOT NULL, created_at TEXT NOT NULL,
 UNIQUE(tenant_id,request_key_hash), UNIQUE(tenant_id,id)
);
CREATE TABLE IF NOT EXISTS payroll_compensation_events (
 id INTEGER PRIMARY KEY, event_key TEXT NOT NULL UNIQUE, tenant_id INTEGER NOT NULL, record_id INTEGER NOT NULL,
 revision_id INTEGER NOT NULL, event_type TEXT NOT NULL, actor_user_id INTEGER NOT NULL REFERENCES users(id),
 state_revision_before INTEGER NOT NULL, state_revision_after INTEGER NOT NULL, command_id INTEGER,
 routing_instance_id INTEGER REFERENCES approval_instances(id), reason_code TEXT, evidence_json TEXT NOT NULL, created_at TEXT NOT NULL,
 UNIQUE(revision_id,state_revision_after,event_type),
 FOREIGN KEY(tenant_id,record_id) REFERENCES payroll_compensation_records(tenant_id,id),
 FOREIGN KEY(tenant_id,revision_id) REFERENCES payroll_compensation_revisions(tenant_id,id),
 FOREIGN KEY(tenant_id,command_id) REFERENCES payroll_compensation_commands(tenant_id,id)
);
CREATE INDEX IF NOT EXISTS ix_compensation_scope ON payroll_compensation_records(tenant_id,record_type,site_id,position_id,employee_id);
CREATE INDEX IF NOT EXISTS ix_compensation_dates ON payroll_compensation_revisions(tenant_id,record_id,status,effective_from,effective_to);
CREATE INDEX IF NOT EXISTS ix_compensation_component ON payroll_compensation_lines(tenant_id,component_code,revision_id);
CREATE INDEX IF NOT EXISTS ix_compensation_baseline ON payroll_compensation_lines(baseline_line_id);
CREATE INDEX IF NOT EXISTS ix_compensation_predecessor ON payroll_compensation_supersessions(old_line_id);
CREATE INDEX IF NOT EXISTS ix_compensation_events ON payroll_compensation_events(tenant_id,revision_id,created_at);
CREATE TRIGGER IF NOT EXISTS trg_comp_records_no_delete BEFORE DELETE ON payroll_compensation_records BEGIN SELECT RAISE(ABORT,'compensation_history_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_records_no_update BEFORE UPDATE ON payroll_compensation_records BEGIN SELECT RAISE(ABORT,'compensation_material_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_revisions_no_delete BEFORE DELETE ON payroll_compensation_revisions BEGIN SELECT RAISE(ABORT,'compensation_history_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_lines_no_delete BEFORE DELETE ON payroll_compensation_lines BEGIN SELECT RAISE(ABORT,'compensation_history_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_lines_no_update BEFORE UPDATE ON payroll_compensation_lines BEGIN SELECT RAISE(ABORT,'compensation_material_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_revision_actors_no_delete BEFORE DELETE ON payroll_compensation_revision_actors BEGIN SELECT RAISE(ABORT,'compensation_history_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_revision_actors_no_update BEFORE UPDATE ON payroll_compensation_revision_actors BEGIN SELECT RAISE(ABORT,'compensation_material_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_supersessions_no_delete BEFORE DELETE ON payroll_compensation_supersessions BEGIN SELECT RAISE(ABORT,'compensation_history_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_supersessions_no_update BEFORE UPDATE ON payroll_compensation_supersessions BEGIN SELECT RAISE(ABORT,'compensation_material_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_commands_no_delete BEFORE DELETE ON payroll_compensation_commands BEGIN SELECT RAISE(ABORT,'compensation_history_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_commands_no_update BEFORE UPDATE ON payroll_compensation_commands BEGIN SELECT RAISE(ABORT,'compensation_material_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_events_no_delete BEFORE DELETE ON payroll_compensation_events BEGIN SELECT RAISE(ABORT,'compensation_history_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_events_no_update BEFORE UPDATE ON payroll_compensation_events BEGIN SELECT RAISE(ABORT,'compensation_material_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_lines_sealed BEFORE INSERT ON payroll_compensation_lines WHEN (SELECT sealed_at FROM payroll_compensation_revisions WHERE id=NEW.revision_id) IS NOT NULL BEGIN SELECT RAISE(ABORT,'compensation_material_sealed'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_revision_actors_sealed BEFORE INSERT ON payroll_compensation_revision_actors WHEN (SELECT sealed_at FROM payroll_compensation_revisions WHERE id=NEW.revision_id) IS NOT NULL BEGIN SELECT RAISE(ABORT,'compensation_material_sealed'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_edges_sealed BEFORE INSERT ON payroll_compensation_supersessions
WHEN (SELECT r.sealed_at FROM payroll_compensation_lines l JOIN payroll_compensation_revisions r ON r.id=l.revision_id WHERE l.id=NEW.new_line_id) IS NOT NULL
BEGIN SELECT RAISE(ABORT,'compensation_material_sealed'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_revision_immutable BEFORE UPDATE ON payroll_compensation_revisions
WHEN OLD.sealed_at IS NOT NULL AND (NEW.record_id IS NOT OLD.record_id OR NEW.tenant_id IS NOT OLD.tenant_id OR NEW.version_no IS NOT OLD.version_no
 OR NEW.effective_from IS NOT OLD.effective_from OR NEW.effective_to IS NOT OLD.effective_to OR NEW.policy_version IS NOT OLD.policy_version
 OR NEW.material_hash IS NOT OLD.material_hash OR NEW.sealed_at IS NOT OLD.sealed_at OR NEW.reason IS NOT OLD.reason
 OR NEW.source_manifest_json IS NOT OLD.source_manifest_json OR NEW.previous_revision_id IS NOT OLD.previous_revision_id
 OR NEW.created_by_user_id IS NOT OLD.created_by_user_id OR NEW.created_at IS NOT OLD.created_at
 OR NEW.revision_key IS NOT OLD.revision_key OR NEW.material_schema_version IS NOT OLD.material_schema_version)
BEGIN SELECT RAISE(ABORT,'compensation_material_immutable'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_revision_state BEFORE UPDATE ON payroll_compensation_revisions
WHEN OLD.sealed_at IS NOT NULL AND (NEW.state_revision!=OLD.state_revision+1 OR NOT (
 (OLD.status='DRAFT' AND NEW.status IN ('PENDING_APPROVAL','CANCELLED')) OR
 (OLD.status='PENDING_APPROVAL' AND NEW.status IN ('APPROVED','REJECTED','CANCELLED'))))
BEGIN SELECT RAISE(ABORT,'compensation_transition_invalid'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_record_scope BEFORE INSERT ON payroll_compensation_records
WHEN NOT EXISTS(SELECT 1 FROM sites WHERE id=NEW.site_id AND tenant_id=NEW.tenant_id)
 OR (NEW.position_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM positions WHERE id=NEW.position_id AND tenant_id=NEW.tenant_id))
 OR NOT EXISTS(SELECT 1 FROM users WHERE id=NEW.created_by_user_id AND tenant_id=NEW.tenant_id)
 OR (NEW.employee_id IS NOT NULL AND NOT EXISTS(SELECT 1 FROM employees WHERE id=NEW.employee_id AND tenant_id=NEW.tenant_id))
BEGIN SELECT RAISE(ABORT,'compensation_scope_denied'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_approval_scope BEFORE UPDATE OF status ON payroll_compensation_revisions
WHEN NEW.status='APPROVED' AND NOT EXISTS(SELECT 1 FROM approval_instances a WHERE a.id=NEW.approval_instance_id
 AND a.tenant_id=NEW.tenant_id AND a.domain_reference=NEW.revision_key AND a.domain_revision=OLD.state_revision
 AND a.material_checksum=OLD.material_hash AND a.approval_type IN ('payroll_compensation_rate','payroll_compensation_exception'))
BEGIN SELECT RAISE(ABORT,'compensation_approval_reference_invalid'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_revision_initial BEFORE INSERT ON payroll_compensation_revisions
WHEN NEW.status!='DRAFT' OR NEW.state_revision!=1 OR NEW.material_hash IS NOT NULL OR NEW.sealed_at IS NOT NULL
 OR NOT EXISTS(SELECT 1 FROM users WHERE id=NEW.created_by_user_id AND tenant_id=NEW.tenant_id)
BEGIN SELECT RAISE(ABORT,'compensation_initial_state_invalid'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_line_baseline BEFORE INSERT ON payroll_compensation_lines
WHEN NOT EXISTS(SELECT 1 FROM payroll_compensation_revisions v JOIN payroll_compensation_records r ON r.id=v.record_id
 WHERE v.id=NEW.revision_id AND v.tenant_id=NEW.tenant_id AND (
 (r.record_type IN ('SITE_POSITION_RATE','EMPLOYEE_RATE') AND NEW.baseline_line_id IS NULL) OR
 (r.record_type='EMPLOYEE_EXCEPTION' AND EXISTS(SELECT 1 FROM payroll_compensation_lines b
 JOIN payroll_compensation_revisions bv ON bv.id=b.revision_id JOIN payroll_compensation_records br ON br.id=bv.record_id
 WHERE b.id=NEW.baseline_line_id AND b.tenant_id=NEW.tenant_id AND bv.status='APPROVED'
 AND br.record_type='SITE_POSITION_RATE' AND br.site_id=r.site_id AND br.position_id=r.position_id
 AND b.component_code=NEW.component_code AND b.currency=NEW.currency AND b.unit=NEW.unit))))
BEGIN SELECT RAISE(ABORT,'compensation_baseline_invalid'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_contributor_scope BEFORE INSERT ON payroll_compensation_revision_actors
WHEN NOT EXISTS(SELECT 1 FROM users WHERE id=NEW.user_id AND tenant_id=NEW.tenant_id)
BEGIN SELECT RAISE(ABORT,'compensation_scope_denied'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_edge_valid BEFORE INSERT ON payroll_compensation_supersessions
WHEN NOT EXISTS(SELECT 1 FROM payroll_compensation_lines n JOIN payroll_compensation_revisions nv ON nv.id=n.revision_id
 JOIN payroll_compensation_records nr ON nr.id=nv.record_id
 JOIN payroll_compensation_lines o ON o.id=NEW.old_line_id JOIN payroll_compensation_revisions ov ON ov.id=o.revision_id
 JOIN payroll_compensation_records ro ON ro.id=ov.record_id
 WHERE n.id=NEW.new_line_id AND n.tenant_id=NEW.tenant_id AND o.tenant_id=NEW.tenant_id AND ov.status='APPROVED'
 AND nr.record_type=ro.record_type AND nr.site_id=ro.site_id AND (nr.record_type='EMPLOYEE_RATE' OR nr.position_id=ro.position_id) AND nr.employee_id IS ro.employee_id
 AND n.component_code=o.component_code AND n.currency=o.currency AND n.unit=o.unit
 AND nv.effective_from=NEW.cutover_date AND ov.effective_from<=NEW.cutover_date
 AND COALESCE(nv.effective_to,'9999-12-31')>=COALESCE(ov.effective_to,'9999-12-31'))
BEGIN SELECT RAISE(ABORT,'compensation_supersession_invalid'); END;
CREATE TRIGGER IF NOT EXISTS trg_comp_approval_overlap BEFORE UPDATE OF status ON payroll_compensation_revisions
WHEN NEW.status='APPROVED' AND EXISTS(
 SELECT 1 FROM payroll_compensation_lines nl JOIN payroll_compensation_records nr ON nr.id=NEW.record_id
 JOIN payroll_compensation_lines ol ON ol.component_code=nl.component_code AND ol.tenant_id=NEW.tenant_id
 JOIN payroll_compensation_revisions ov ON ov.id=ol.revision_id AND ov.status='APPROVED' AND ov.id!=NEW.id
 JOIN payroll_compensation_records ro ON ro.id=ov.record_id
 WHERE nl.revision_id=NEW.id AND nr.record_type=ro.record_type AND nr.site_id=ro.site_id AND (nr.record_type='EMPLOYEE_RATE' OR nr.position_id=ro.position_id)
 AND nr.employee_id IS ro.employee_id AND ov.effective_from<=COALESCE(NEW.effective_to,'9999-12-31')
 AND min(COALESCE(ov.effective_to,'9999-12-31'),COALESCE((SELECT date(min(s.cutover_date),'-1 day')
 FROM payroll_compensation_supersessions s JOIN payroll_compensation_lines sl ON sl.id=s.new_line_id
 JOIN payroll_compensation_revisions sv ON sv.id=sl.revision_id WHERE s.old_line_id=ol.id AND (sv.status='APPROVED' OR sv.id=NEW.id)), '9999-12-31'))>=NEW.effective_from)
BEGIN SELECT RAISE(ABORT,'compensation_approved_overlap'); END;
