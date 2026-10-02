-- Add the final DANRU route to Approval Routing policy storage.
-- Caller must disable foreign_keys before this transaction and restore it after
-- postflight. Primary keys are copied unchanged so approval_instances.policy_id
-- remains valid.

BEGIN IMMEDIATE;

DROP TRIGGER IF EXISTS trg_approval_policies_no_delete;

CREATE TABLE approval_routing_policies_danru_primary_new (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  policy_key TEXT NOT NULL UNIQUE,
  tenant_id INTEGER NOT NULL,
  approval_type TEXT NOT NULL,
  scope_type TEXT NOT NULL CHECK(scope_type IN ('SITE', 'CLIENT', 'TENANT')),
  scope_id INTEGER,
  route_key TEXT NOT NULL CHECK(route_key IN (
    'legacy_current',
    'admin_direct',
    'supervisor_primary',
    'supervisor_then_admin',
    'coordinator_primary',
    'coordinator_then_supervisor',
    'coordinator_then_admin',
    'coordinator_then_supervisor_then_admin'
  )),
  sla_minutes INTEGER NOT NULL CHECK(sla_minutes BETWEEN 1 AND 525600),
  takeover_after_sla INTEGER NOT NULL DEFAULT 0 CHECK(takeover_after_sla IN (0, 1)),
  risk_rules_json TEXT NOT NULL DEFAULT '{}',
  version INTEGER NOT NULL CHECK(version >= 1),
  effective_from TEXT NOT NULL,
  effective_to TEXT,
  status TEXT NOT NULL DEFAULT 'DRAFT' CHECK(status IN ('DRAFT', 'ACTIVE', 'INACTIVE', 'EXPIRED')),
  activated_by_user_id INTEGER,
  activated_at TEXT,
  deactivated_by_user_id INTEGER,
  deactivated_at TEXT,
  created_by_user_id INTEGER NOT NULL,
  created_at TEXT NOT NULL,
  updated_by_user_id INTEGER NOT NULL,
  updated_at TEXT NOT NULL,
  CHECK(
    (scope_type = 'TENANT' AND scope_id IS NULL) OR
    (scope_type IN ('SITE', 'CLIENT') AND scope_id IS NOT NULL)
  ),
  CHECK(effective_to IS NULL OR effective_to >= effective_from),
  FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
  FOREIGN KEY(activated_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(deactivated_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(created_by_user_id) REFERENCES users(id) ON DELETE RESTRICT,
  FOREIGN KEY(updated_by_user_id) REFERENCES users(id) ON DELETE RESTRICT
);

INSERT INTO approval_routing_policies_danru_primary_new (
  id, policy_key, tenant_id, approval_type, scope_type, scope_id, route_key,
  sla_minutes, takeover_after_sla, risk_rules_json, version, effective_from,
  effective_to, status, activated_by_user_id, activated_at,
  deactivated_by_user_id, deactivated_at, created_by_user_id, created_at,
  updated_by_user_id, updated_at
)
SELECT
  id, policy_key, tenant_id, approval_type, scope_type, scope_id, route_key,
  sla_minutes, takeover_after_sla, risk_rules_json, version, effective_from,
  effective_to, status, activated_by_user_id, activated_at,
  deactivated_by_user_id, deactivated_at, created_by_user_id, created_at,
  updated_by_user_id, updated_at
FROM approval_routing_policies;

DROP TABLE approval_routing_policies;
ALTER TABLE approval_routing_policies_danru_primary_new
  RENAME TO approval_routing_policies;

CREATE UNIQUE INDEX uq_approval_policy_version
  ON approval_routing_policies(tenant_id, approval_type, scope_type, COALESCE(scope_id, 0), version);
CREATE INDEX idx_approval_policy_resolution
  ON approval_routing_policies(tenant_id, approval_type, status, scope_type, scope_id, effective_from, effective_to, version);

CREATE TRIGGER trg_approval_policies_no_delete
BEFORE DELETE ON approval_routing_policies BEGIN
  SELECT RAISE(ABORT, 'approval_routing_policies cannot be deleted');
END;
