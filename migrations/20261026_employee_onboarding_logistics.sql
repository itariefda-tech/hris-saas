-- Onboarding Logistics & Process Kepegawaian Checklist Migration
-- Binds Registration Fee, Recruitment Admin Docs, Logistics Distribution, and Operational Induction

CREATE TABLE IF NOT EXISTS employee_onboarding_checklists (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  tenant_id INTEGER NOT NULL DEFAULT 1,
  employee_id INTEGER NOT NULL,
  site_id INTEGER NOT NULL,
  assignment_id INTEGER,
  form_date TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'DRAFT',
  candidate_name TEXT,
  project_name TEXT,
  position_name TEXT,
  operational_induction_passed INTEGER NOT NULL DEFAULT 0,
  induction_date TEXT,
  completeness_status TEXT NOT NULL DEFAULT 'KURANG',
  shortage_items_json TEXT,
  notes TEXT,
  created_by_user_id INTEGER,
  updated_by_user_id INTEGER,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  deleted_at TEXT,
  FOREIGN KEY(employee_id) REFERENCES employees(id),
  FOREIGN KEY(site_id) REFERENCES sites(id)
);

CREATE INDEX IF NOT EXISTS idx_onboarding_checklists_employee ON employee_onboarding_checklists(employee_id, site_id);
CREATE INDEX IF NOT EXISTS idx_onboarding_checklists_tenant ON employee_onboarding_checklists(tenant_id, form_date);

CREATE TABLE IF NOT EXISTS employee_registration_fees (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  checklist_id INTEGER NOT NULL,
  tenant_id INTEGER NOT NULL DEFAULT 1,
  employee_id INTEGER NOT NULL,
  payment_date TEXT,
  duty_start_date TEXT,
  total_fee REAL NOT NULL DEFAULT 0,
  down_payment REAL NOT NULL DEFAULT 0,
  remaining_balance REAL NOT NULL DEFAULT 0,
  monthly_installment REAL NOT NULL DEFAULT 0,
  installment_count INTEGER NOT NULL DEFAULT 0,
  deduction_start_period TEXT,
  cashier_name TEXT,
  receiver_name TEXT,
  hrd_officer_name TEXT,
  status TEXT NOT NULL DEFAULT 'ACTIVE',
  payroll_ledger_ref TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY(checklist_id) REFERENCES employee_onboarding_checklists(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_registration_fees_employee ON employee_registration_fees(employee_id, status);
CREATE INDEX IF NOT EXISTS idx_registration_fees_checklist ON employee_registration_fees(checklist_id);

CREATE TABLE IF NOT EXISTS employee_recruitment_admin_docs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  checklist_id INTEGER NOT NULL,
  tenant_id INTEGER NOT NULL DEFAULT 1,
  doc_code TEXT NOT NULL,
  doc_name TEXT NOT NULL,
  is_checked INTEGER NOT NULL DEFAULT 0,
  notes TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY(checklist_id) REFERENCES employee_onboarding_checklists(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_recruitment_docs_checklist ON employee_recruitment_admin_docs(checklist_id);

CREATE TABLE IF NOT EXISTS employee_logistics_distributions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  checklist_id INTEGER NOT NULL,
  tenant_id INTEGER NOT NULL DEFAULT 1,
  category TEXT NOT NULL,
  item_code TEXT NOT NULL,
  item_name TEXT NOT NULL,
  size TEXT,
  quantity INTEGER NOT NULL DEFAULT 0,
  received_status TEXT NOT NULL DEFAULT 'RECEIVED',
  notes TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY(checklist_id) REFERENCES employee_onboarding_checklists(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_logistics_dist_checklist ON employee_logistics_distributions(checklist_id, category);

