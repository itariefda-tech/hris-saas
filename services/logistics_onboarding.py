"""Logistics Onboarding & Process Kepegawaian Service.

Binds:
1. Registration Fee (Tanda Terima Registrasi) & Payroll Deduction Installment.
2. Recruitment Admin Documents Checklist.
3. Logistics & Uniform Distribution (Tanda Terima Logistik).
4. Operational Induction (Induksi Operasional).
"""
from __future__ import annotations

from datetime import datetime
import json
import sqlite3
from typing import Any, Dict, List, Optional


DEFAULT_RECRUITMENT_ADMIN_DOCS = [
    {"code": "reg_statement", "name": "Surat Pernyataan Registrasi"},
    {"code": "bank_account_form", "name": "Form Rekening Bank"},
    {"code": "pre_employment_induction", "name": "Pre Employment Induction"},
    {"code": "assignment_letter_spt", "name": "Surat Tugas (SPT)"},
    {"code": "training_statement", "name": "Surat Pernyataan Training"},
    {"code": "photo", "name": "Foto"},
]

DEFAULT_LOGISTICS_ITEMS = [
    # Kategori 1: Pakaian & Sepatu (UNIFORM_SHOES)
    {"code": "seragam_psh", "name": "Seragam PSH", "category": "UNIFORM_SHOES", "has_size": True},
    {"code": "seragam_safari", "name": "Seragam Safari", "category": "UNIFORM_SHOES", "has_size": True},
    {"code": "seragam_pdh", "name": "Seragam PDH", "category": "UNIFORM_SHOES", "has_size": True},
    {"code": "seragam_pdl", "name": "Seragam PDL", "category": "UNIFORM_SHOES", "has_size": True},
    {"code": "seragam_pdl_sus", "name": "Seragam PDL SUS", "category": "UNIFORM_SHOES", "has_size": True},
    {"code": "sepatu_pdh", "name": "Sepatu PDH", "category": "UNIFORM_SHOES", "has_size": True},
    {"code": "sepatu_pdl", "name": "Sepatu PDL", "category": "UNIFORM_SHOES", "has_size": True},
    {"code": "sepatu_pdl_safety", "name": "Sepatu PDL Safety", "category": "UNIFORM_SHOES", "has_size": True},
    {"code": "sepatu_pdl_secwan", "name": "Sepatu PDL Secwan", "category": "UNIFORM_SHOES", "has_size": True},
    {"code": "kaos_dalam", "name": "Kaos Dalam", "category": "UNIFORM_SHOES", "has_size": True},
    {"code": "kopel_hitam_lalin", "name": "Kopel Hitam Lalin", "category": "UNIFORM_SHOES", "has_size": True},
    {"code": "kopel_putih_lalin", "name": "Kopel Putih Lalin", "category": "UNIFORM_SHOES", "has_size": True},

    # Kategori 2: Aksesoris & Atribut (ACCESSORIES)
    {"code": "kopel_hitam", "name": "Kopel Hitam", "category": "ACCESSORIES", "has_size": False},
    {"code": "kopel_putih", "name": "Kopel Putih", "category": "ACCESSORIES", "has_size": False},
    {"code": "talikur_pluit_hitam", "name": "Talikur Pluit Hitam", "category": "ACCESSORIES", "has_size": False},
    {"code": "talikur_pluit_putih", "name": "Talikur Pluit Putih", "category": "ACCESSORIES", "has_size": False},
    {"code": "topi_sec_jaring", "name": "Topi Security Jaring", "category": "ACCESSORIES", "has_size": False},
    {"code": "topi_sec", "name": "Topi Security", "category": "ACCESSORIES", "has_size": False},
    {"code": "topi_ped_pdh", "name": "Topi PED PDH", "category": "ACCESSORIES", "has_size": False},
    {"code": "sabuk_perekat", "name": "Sabuk Perekat", "category": "ACCESSORIES", "has_size": False},
    {"code": "karet_komando", "name": "Karet Komando", "category": "ACCESSORIES", "has_size": False},
    {"code": "kaos_kaki", "name": "Kaos Kaki", "category": "ACCESSORIES", "has_size": False},
    {"code": "logo_gmi", "name": "Logo GMI", "category": "ACCESSORIES", "has_size": False},
    {"code": "atribut", "name": "Atribut", "category": "ACCESSORIES", "has_size": False},

    # Kategori 3: Peralatan Tugas & ID (TACTICAL_ID)
    {"code": "pr24", "name": "PR 24 (H) (P)", "category": "TACTICAL_ID", "has_size": False},
    {"code": "ring_pr24", "name": "Ring PR 24 (H) (P)", "category": "TACTICAL_ID", "has_size": False},
    {"code": "borgol", "name": "Borgol", "category": "TACTICAL_ID", "has_size": False},
    {"code": "sarung_borgol", "name": "Sarung Borgol (H) (P)", "category": "TACTICAL_ID", "has_size": False},
    {"code": "rompi_sec", "name": "Rompi Security", "category": "TACTICAL_ID", "has_size": False},
    {"code": "pin_kewenangan", "name": "Pin Kewenangan", "category": "TACTICAL_ID", "has_size": False},
    {"code": "badge_pangkat", "name": "Badge Pangkat", "category": "TACTICAL_ID", "has_size": False},
    {"code": "id_card", "name": "ID Card", "category": "TACTICAL_ID", "has_size": False},
    {"code": "name_tag", "name": "Name Tag", "category": "TACTICAL_ID", "has_size": False},
    {"code": "pin_gmi", "name": "PIN GMI", "category": "TACTICAL_ID", "has_size": False},
]


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Ensure logistics and kepegawaian checklist tables exist idempotently."""
    conn.execute(
        """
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
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_onboarding_checklists_employee
        ON employee_onboarding_checklists(employee_id, site_id);
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_onboarding_checklists_tenant
        ON employee_onboarding_checklists(tenant_id, form_date);
        """
    )

    conn.execute(
        """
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
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_registration_fees_employee
        ON employee_registration_fees(employee_id, status);
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_registration_fees_checklist
        ON employee_registration_fees(checklist_id);
        """
    )

    conn.execute(
        """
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
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_recruitment_docs_checklist
        ON employee_recruitment_admin_docs(checklist_id);
        """
    )

    conn.execute(
        """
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
        """
    )
    conn.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_logistics_dist_checklist
        ON employee_logistics_distributions(checklist_id, category);
        """
    )


def calculate_fee_breakdown(
    total_fee: float,
    down_payment: float,
    tenor_months: int,
) -> Dict[str, float]:
    """Calculate remaining balance and monthly installment."""
    tot = max(0.0, float(total_fee or 0.0))
    dp = max(0.0, float(down_payment or 0.0))
    remaining = max(0.0, tot - dp)
    tenor = max(0, int(tenor_months or 0))
    monthly = round(remaining / tenor, 2) if tenor > 0 else 0.0
    return {
        "total_fee": tot,
        "down_payment": dp,
        "remaining_balance": remaining,
        "tenor_months": tenor,
        "monthly_installment": monthly,
    }


def create_checklist(
    conn: sqlite3.Connection,
    payload: Dict[str, Any],
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Create a new onboarding kepegawaian & logistics checklist."""
    ensure_schema(conn)

    employee_id = int(payload["employee_id"])
    site_id = int(payload["site_id"])
    tenant_id = int(payload.get("tenant_id") or 1)
    assignment_id = payload.get("assignment_id")
    form_date = payload.get("form_date") or datetime.now().strftime("%Y-%m-%d")

    candidate_name = payload.get("candidate_name") or ""
    project_name = payload.get("project_name") or ""
    position_name = payload.get("position_name") or ""

    if not candidate_name and employee_id:
        try:
            emp = conn.execute("SELECT name, full_name FROM employees WHERE id = ?", (employee_id,)).fetchone()
            if emp:
                candidate_name = emp["name"] or emp["full_name"] or ""
        except Exception:
            pass

    if not project_name and site_id:
        try:
            st = conn.execute("SELECT name FROM sites WHERE id = ?", (site_id,)).fetchone()
            if st:
                project_name = st["name"] or ""
        except Exception:
            pass

    if not position_name and employee_id:
        try:
            asg = conn.execute("SELECT job_title FROM assignments WHERE employee_id = ? AND status = 'ACTIVE' ORDER BY id DESC LIMIT 1", (employee_id,)).fetchone()
            if asg and asg["job_title"]:
                position_name = asg["job_title"]
        except Exception:
            pass

    if not assignment_id and employee_id:
        try:
            asg = conn.execute("SELECT id FROM assignments WHERE employee_id = ? AND status = 'ACTIVE' ORDER BY id DESC LIMIT 1", (employee_id,)).fetchone()
            if asg and asg["id"]:
                assignment_id = asg["id"]
        except Exception:
            pass

    operational_induction = 1 if payload.get("operational_induction_passed") in (1, True, "1", "true", "yes", "YES") else 0
    induction_date = payload.get("induction_date") or (form_date if operational_induction else None)

    completeness_status = str(payload.get("completeness_status") or "").upper()
    shortage_items = payload.get("shortage_items")

    # Auto-calculate completeness_status and shortage_items if logistics_items are provided
    logistics_input = payload.get("logistics_items")
    if logistics_input and isinstance(logistics_input, list):
        detected_shortages = []
        for item in logistics_input:
            qty = int(item.get("quantity") or 0)
            rec_status = str(item.get("received_status") or ("RECEIVED" if qty > 0 else "NOT_ELIGIBLE")).upper()
            if qty > 0 and rec_status != "RECEIVED":
                name = item.get("name") or item.get("item_name") or item.get("code") or "Item"
                size = item.get("size")
                desc = f"{name} ({size})" if size else name
                detected_shortages.append(f"{desc} [{qty}x]")
        
        if not shortage_items and detected_shortages:
            shortage_items = detected_shortages
            completeness_status = "KURANG"
        elif not detected_shortages and not shortage_items:
            completeness_status = "LENGKAP"
            shortage_items = []
        elif detected_shortages:
            completeness_status = "KURANG"

    if completeness_status not in ("LENGKAP", "KURANG"):
        completeness_status = "KURANG" if shortage_items else "LENGKAP"

    if isinstance(shortage_items, list):
        shortage_items_json = json.dumps(shortage_items)
    else:
        shortage_items_json = str(shortage_items or "[]")

    notes = payload.get("notes") or ""
    status = payload.get("status") or "DRAFT"
    now_str = _now()

    cursor = conn.execute(
        """
        INSERT INTO employee_onboarding_checklists (
          tenant_id, employee_id, site_id, assignment_id, form_date,
          status, candidate_name, project_name, position_name,
          operational_induction_passed, induction_date,
          completeness_status, shortage_items_json, notes,
          created_by_user_id, updated_by_user_id,
          created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            tenant_id,
            employee_id,
            site_id,
            assignment_id,
            form_date,
            status,
            candidate_name,
            project_name,
            position_name,
            operational_induction,
            induction_date,
            completeness_status,
            shortage_items_json,
            notes,
            user_id,
            user_id,
            now_str,
            now_str,
        ),
    )
    checklist_id = cursor.lastrowid

    # 1. Registration Fee
    reg = payload.get("registration_fee") or {}
    total_fee = float(reg.get("total_fee") or 0.0)
    down_payment = float(reg.get("down_payment") or 0.0)
    tenor_months = int(reg.get("tenor_months") or 0)
    calc = calculate_fee_breakdown(total_fee, down_payment, tenor_months)

    payment_date = reg.get("payment_date") or form_date
    duty_start_date = reg.get("duty_start_date") or form_date
    deduction_start_period = reg.get("deduction_start_period") or ""
    cashier_name = reg.get("cashier_name") or ""
    receiver_name = reg.get("receiver_name") or ""
    hrd_officer_name = reg.get("hrd_officer_name") or ""

    conn.execute(
        """
        INSERT INTO employee_registration_fees (
          checklist_id, tenant_id, employee_id, payment_date, duty_start_date,
          total_fee, down_payment, remaining_balance, monthly_installment,
          installment_count, deduction_start_period,
          cashier_name, receiver_name, hrd_officer_name,
          status, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?)
        """,
        (
            checklist_id,
            tenant_id,
            employee_id,
            payment_date,
            duty_start_date,
            calc["total_fee"],
            calc["down_payment"],
            calc["remaining_balance"],
            calc["monthly_installment"],
            calc["tenor_months"],
            deduction_start_period,
            cashier_name,
            receiver_name,
            hrd_officer_name,
            now_str,
            now_str,
        ),
    )

    # 2. Recruitment Admin Docs
    docs_input = payload.get("admin_docs")
    if docs_input and isinstance(docs_input, list):
        for doc in docs_input:
            code = doc.get("code") or doc.get("doc_code")
            name = doc.get("name") or doc.get("doc_name")
            is_checked = 1 if doc.get("is_checked") in (1, True, "1", "true") else 0
            doc_notes = doc.get("notes") or ""
            conn.execute(
                """
                INSERT INTO employee_recruitment_admin_docs (
                  checklist_id, tenant_id, doc_code, doc_name, is_checked, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (checklist_id, tenant_id, code, name, is_checked, doc_notes, now_str),
            )
    else:
        # Seed defaults
        for doc in DEFAULT_RECRUITMENT_ADMIN_DOCS:
            conn.execute(
                """
                INSERT INTO employee_recruitment_admin_docs (
                  checklist_id, tenant_id, doc_code, doc_name, is_checked, notes, created_at
                ) VALUES (?, ?, ?, ?, 0, '', ?)
                """,
                (checklist_id, tenant_id, doc["code"], doc["name"], now_str),
            )

    # 3. Logistics Items
    logistics_input = payload.get("logistics_items")
    if logistics_input and isinstance(logistics_input, list):
        for item in logistics_input:
            cat = item.get("category") or "UNIFORM_SHOES"
            code = item.get("code") or item.get("item_code")
            name = item.get("name") or item.get("item_name")
            size = item.get("size") or ""
            qty = int(item.get("quantity") or 0)
            rec_status = item.get("received_status") or ("RECEIVED" if qty > 0 else "NOT_ELIGIBLE")
            item_notes = item.get("notes") or ""
            conn.execute(
                """
                INSERT INTO employee_logistics_distributions (
                  checklist_id, tenant_id, category, item_code, item_name,
                  size, quantity, received_status, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (checklist_id, tenant_id, cat, code, name, size, qty, rec_status, item_notes, now_str),
            )
    else:
        # Seed defaults
        for item in DEFAULT_LOGISTICS_ITEMS:
            conn.execute(
                """
                INSERT INTO employee_logistics_distributions (
                  checklist_id, tenant_id, category, item_code, item_name,
                  size, quantity, received_status, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, '', 0, 'SHORTAGE', '', ?)
                """,
                (checklist_id, tenant_id, item["category"], item["code"], item["name"], now_str),
            )

    return get_checklist(conn, checklist_id)


def update_checklist(
    conn: sqlite3.Connection,
    checklist_id: int,
    payload: Dict[str, Any],
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Update an existing onboarding checklist."""
    ensure_schema(conn)
    existing = get_checklist(conn, checklist_id)
    if not existing:
        raise ValueError(f"Checklist with ID {checklist_id} not found.")

    now_str = _now()
    form_date = payload.get("form_date", existing["form_date"])
    status = payload.get("status", existing["status"])
    candidate_name = payload.get("candidate_name", existing["candidate_name"])
    project_name = payload.get("project_name", existing["project_name"])
    position_name = payload.get("position_name", existing["position_name"])

    if "operational_induction_passed" in payload:
        operational_induction = 1 if payload["operational_induction_passed"] in (1, True, "1", "true", "yes", "YES") else 0
    else:
        operational_induction = existing["operational_induction_passed"]

    induction_date = payload.get("induction_date", existing["induction_date"])
    completeness_status = str(payload.get("completeness_status", existing["completeness_status"])).upper()
    if completeness_status not in ("LENGKAP", "KURANG"):
        completeness_status = "KURANG"

    shortage_items = payload.get("shortage_items")
    if shortage_items is not None:
        shortage_items_json = json.dumps(shortage_items) if isinstance(shortage_items, list) else str(shortage_items)
    else:
        shortage_items_json = existing["shortage_items_json"]

    notes = payload.get("notes", existing["notes"])

    conn.execute(
        """
        UPDATE employee_onboarding_checklists
        SET form_date=?, status=?, candidate_name=?, project_name=?, position_name=?,
            operational_induction_passed=?, induction_date=?,
            completeness_status=?, shortage_items_json=?, notes=?,
            updated_by_user_id=?, updated_at=?
        WHERE id=?
        """,
        (
            form_date,
            status,
            candidate_name,
            project_name,
            position_name,
            operational_induction,
            induction_date,
            completeness_status,
            shortage_items_json,
            notes,
            user_id,
            now_str,
            checklist_id,
        ),
    )

    # Update Registration Fee if provided
    if "registration_fee" in payload:
        reg = payload["registration_fee"]
        total_fee = float(reg.get("total_fee", existing["registration_fee"]["total_fee"]))
        down_payment = float(reg.get("down_payment", existing["registration_fee"]["down_payment"]))
        tenor_months = int(reg.get("tenor_months", existing["registration_fee"]["installment_count"]))
        calc = calculate_fee_breakdown(total_fee, down_payment, tenor_months)

        payment_date = reg.get("payment_date", existing["registration_fee"]["payment_date"])
        duty_start_date = reg.get("duty_start_date", existing["registration_fee"]["duty_start_date"])
        deduction_start_period = reg.get("deduction_start_period", existing["registration_fee"]["deduction_start_period"])
        cashier_name = reg.get("cashier_name", existing["registration_fee"]["cashier_name"])
        receiver_name = reg.get("receiver_name", existing["registration_fee"]["receiver_name"])
        hrd_officer_name = reg.get("hrd_officer_name", existing["registration_fee"]["hrd_officer_name"])

        conn.execute(
            """
            UPDATE employee_registration_fees
            SET payment_date=?, duty_start_date=?, total_fee=?, down_payment=?,
                remaining_balance=?, monthly_installment=?, installment_count=?,
                deduction_start_period=?, cashier_name=?, receiver_name=?, hrd_officer_name=?,
                updated_at=?
            WHERE checklist_id=?
            """,
            (
                payment_date,
                duty_start_date,
                calc["total_fee"],
                calc["down_payment"],
                calc["remaining_balance"],
                calc["monthly_installment"],
                calc["tenor_months"],
                deduction_start_period,
                cashier_name,
                receiver_name,
                hrd_officer_name,
                now_str,
                checklist_id,
            ),
        )

    # Update Admin Docs if provided
    if "admin_docs" in payload and isinstance(payload["admin_docs"], list):
        conn.execute("DELETE FROM employee_recruitment_admin_docs WHERE checklist_id=?", (checklist_id,))
        for doc in payload["admin_docs"]:
            code = doc.get("code") or doc.get("doc_code")
            name = doc.get("name") or doc.get("doc_name")
            is_checked = 1 if doc.get("is_checked") in (1, True, "1", "true") else 0
            doc_notes = doc.get("notes") or ""
            conn.execute(
                """
                INSERT INTO employee_recruitment_admin_docs (
                  checklist_id, tenant_id, doc_code, doc_name, is_checked, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (checklist_id, existing["tenant_id"], code, name, is_checked, doc_notes, now_str),
            )

    # Update Logistics Items if provided
    if "logistics_items" in payload and isinstance(payload["logistics_items"], list):
        conn.execute("DELETE FROM employee_logistics_distributions WHERE checklist_id=?", (checklist_id,))
        for item in payload["logistics_items"]:
            cat = item.get("category") or "UNIFORM_SHOES"
            code = item.get("code") or item.get("item_code")
            name = item.get("name") or item.get("item_name")
            size = item.get("size") or ""
            qty = int(item.get("quantity") or 0)
            rec_status = item.get("received_status") or ("RECEIVED" if qty > 0 else "NOT_ELIGIBLE")
            item_notes = item.get("notes") or ""
            conn.execute(
                """
                INSERT INTO employee_logistics_distributions (
                  checklist_id, tenant_id, category, item_code, item_name,
                  size, quantity, received_status, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (checklist_id, existing["tenant_id"], cat, code, name, size, qty, rec_status, item_notes, now_str),
            )

    return get_checklist(conn, checklist_id)


def get_checklist(conn: sqlite3.Connection, checklist_id: int) -> Optional[Dict[str, Any]]:
    """Retrieve full onboarding checklist with all sub-tables."""
    ensure_schema(conn)
    row = conn.execute(
        """
        SELECT c.*, e.name AS employee_name, e.nik AS employee_nik, s.name AS site_name
        FROM employee_onboarding_checklists c
        LEFT JOIN employees e ON c.employee_id = e.id
        LEFT JOIN sites s ON c.site_id = s.id
        WHERE c.id = ? AND c.deleted_at IS NULL
        """,
        (checklist_id,),
    ).fetchone()

    if not row:
        return None

    # Convert row to dict
    cols = [col[0] for col in conn.execute("SELECT * FROM employee_onboarding_checklists LIMIT 0").description]
    checklist = dict(zip(cols, row[:len(cols)]))
    checklist["employee_name"] = row["employee_name"] if "employee_name" in row.keys() else checklist.get("candidate_name")
    checklist["employee_nik"] = row["employee_nik"] if "employee_nik" in row.keys() else ""
    checklist["site_name"] = row["site_name"] if "site_name" in row.keys() else checklist.get("project_name")

    # Fetch Registration Fee
    fee_row = conn.execute(
        "SELECT * FROM employee_registration_fees WHERE checklist_id = ?",
        (checklist_id,),
    ).fetchone()
    if fee_row:
        fee_cols = [col[0] for col in conn.execute("SELECT * FROM employee_registration_fees LIMIT 0").description]
        checklist["registration_fee"] = dict(zip(fee_cols, fee_row))
    else:
        checklist["registration_fee"] = {}

    # Fetch Admin Docs
    doc_rows = conn.execute(
        "SELECT * FROM employee_recruitment_admin_docs WHERE checklist_id = ? ORDER BY id ASC",
        (checklist_id,),
    ).fetchall()
    doc_cols = [col[0] for col in conn.execute("SELECT * FROM employee_recruitment_admin_docs LIMIT 0").description]
    checklist["admin_docs"] = [dict(zip(doc_cols, r)) for r in doc_rows]

    # Fetch Logistics Items
    log_rows = conn.execute(
        "SELECT * FROM employee_logistics_distributions WHERE checklist_id = ? ORDER BY id ASC",
        (checklist_id,),
    ).fetchall()
    log_cols = [col[0] for col in conn.execute("SELECT * FROM employee_logistics_distributions LIMIT 0").description]
    checklist["logistics_items"] = [dict(zip(log_cols, r)) for r in log_rows]

    # Parse shortage items JSON
    try:
        checklist["shortage_items"] = json.loads(checklist.get("shortage_items_json") or "[]")
    except Exception:
        checklist["shortage_items"] = []

    return checklist


def list_checklists(
    conn: sqlite3.Connection,
    tenant_id: Optional[int] = None,
    site_id: Optional[int] = None,
    employee_id: Optional[int] = None,
    search: Optional[str] = None,
    completeness_status: Optional[str] = None,
    limit: Optional[int] = 100,
    offset: int = 0,
) -> List[Dict[str, Any]]:
    """List onboarding checklists with optional filters."""
    ensure_schema(conn)
    query = """
        SELECT c.id, c.tenant_id, c.employee_id, c.site_id, c.assignment_id, c.form_date,
               c.status, c.candidate_name, c.project_name, c.position_name,
               c.operational_induction_passed, c.completeness_status,
               c.created_at, c.updated_at,
               e.name AS employee_name, e.nik AS employee_nik,
               s.name AS site_name,
               r.total_fee, r.down_payment, r.remaining_balance, r.monthly_installment,
               r.installment_count, r.status AS fee_status
        FROM employee_onboarding_checklists c
        LEFT JOIN employees e ON c.employee_id = e.id
        LEFT JOIN sites s ON c.site_id = s.id
        LEFT JOIN employee_registration_fees r ON c.id = r.checklist_id
        WHERE c.deleted_at IS NULL
    """
    params: List[Any] = []
    if tenant_id:
        query += " AND c.tenant_id = ?"
        params.append(tenant_id)
    if site_id:
        query += " AND c.site_id = ?"
        params.append(site_id)
    if employee_id:
        query += " AND c.employee_id = ?"
        params.append(employee_id)
    if completeness_status:
        query += " AND upper(c.completeness_status) = ?"
        params.append(str(completeness_status).strip().upper())
    if search:
        q = f"%{str(search).strip()}%"
        query += " AND (e.name LIKE ? OR e.nik LIKE ? OR c.candidate_name LIKE ? OR c.project_name LIKE ? OR s.name LIKE ?)"
        params.extend([q] * 5)

    if limit is not None:
        query += " ORDER BY c.id DESC LIMIT ? OFFSET ?"
        params.extend([limit, offset])
    else:
        query += " ORDER BY c.id DESC"

    rows = conn.execute(query, params).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        result.append(d)
    return result


def sync_registration_fee_to_payroll(
    conn: sqlite3.Connection,
    checklist_id: int,
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """Sync registration fee to payroll deduction ledger status."""
    ensure_schema(conn)
    now_str = _now()
    conn.execute(
        """
        UPDATE employee_registration_fees
        SET status = 'SYNCED_PAYROLL',
            payroll_ledger_ref = ?,
            updated_at = ?
        WHERE checklist_id = ?
        """,
        (f"REG-CHK-{checklist_id}-{now_str[:10]}", now_str, checklist_id),
    )
    conn.execute(
        """
        UPDATE employee_onboarding_checklists
        SET status = 'VERIFIED',
            updated_by_user_id = ?,
            updated_at = ?
        WHERE id = ?
        """,
        (user_id, now_str, checklist_id),
    )
    return get_checklist(conn, checklist_id)

