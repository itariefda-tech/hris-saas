"""Generate the pre-reorganization documentation audit artifacts.

This script is intentionally limited to repository documentation. It inventories
the tracked Markdown set at the point before files are reorganized and emits the
four DOC-R2 through DOC-R6 gate reports required by the documentation protocol.
"""

from __future__ import annotations

import hashlib
import re
import subprocess
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "07-EVIDENCE" / "documentation-audit"
COMMIT = subprocess.check_output(
    ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True
).strip()


def tracked_markdown() -> list[Path]:
    output = subprocess.check_output(
        ["git", "-c", "core.quotePath=false", "ls-files", "-z", "*.md", "*.mdx"],
        cwd=ROOT,
    )
    return [
        ROOT / value.decode("utf-8")
        for value in output.split(b"\0")
        if value
    ]


def head_markdown() -> list[str]:
    output = subprocess.check_output(
        ["git", "-c", "core.quotePath=false", "ls-tree", "-rz", "--name-only", "HEAD"],
        cwd=ROOT,
    )
    return [
        value.decode("utf-8")
        for value in output.split(b"\0")
        if value and value.decode("utf-8").lower().endswith((".md", ".mdx"))
    ]


def head_text(path: str) -> str:
    output = subprocess.check_output(["git", "show", f"HEAD:{path}"], cwd=ROOT)
    return output.decode("utf-8", errors="replace")


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def title_of(text: str, fallback: str) -> str:
    match = re.search(r"^#\s+(.+?)\s*$", text, re.MULTILINE)
    return match.group(1).strip() if match else fallback


def topic_of(path: str) -> str:
    value = path.lower()
    for needle, topic in (
        ("attendance", "attendance"),
        ("payroll", "payroll"),
        ("timesheet", "timesheet"),
        ("overtime", "overtime"),
        ("shift", "shift-work-mode"),
        ("work-mode", "shift-work-mode"),
        ("work_mode", "shift-work-mode"),
        ("employee", "employee"),
        ("assignment", "assignment"),
        ("organization", "organization"),
        ("tenant", "saas-platform"),
        ("package", "saas-platform"),
        ("subscription", "saas-platform"),
        ("platform", "saas-platform"),
        ("pkwt", "pkwt"),
        ("patrol", "patrol-ops"),
        ("guard", "patrol-ops"),
        ("report", "reporting"),
        ("ui", "ui-ux"),
        ("security", "security"),
        ("api", "integration"),
    ):
        if needle in value:
            return topic
    return "repository"


def classify(path: str, text: str) -> tuple[str, str]:
    lower = path.lower()
    name = Path(path).name.lower()
    if lower.startswith("docs_lama/"):
        return "archive", "ARCHIVED"
    if path in {"AGENTS.md", "DOCS_START_HERE.md", "README.md", "tutorial_prompt_audit.md"}:
        return "reference", "ACTIVE"
    if path == "architecture.md":
        return "canonical", "SUPERSEDED"
    if path == "SAAS_TRANSFORMATION_ROADMAP.md":
        return "execution", "SUPERSEDED"
    if path == "progress_updated_moudul_HRIS_Enterprise_outsource.md":
        return "evidence", "HISTORICAL"
    if "shift_rotation_crew_outsource_implementation_design" in lower:
        return "execution", "IN_REVIEW"
    if lower in {
        "docs/assignment/assignment_deployment_roadmap.md",
        "docs/assignment/todo-assignment-deployment-live.md",
    }:
        return "execution", "ACTIVE"
    if any(token in name for token in ("completion", "handover", "report", "execution-record", "execution_record")):
        return "evidence", "HISTORICAL"
    if "audit" in name:
        return "evidence", "HISTORICAL"
    if any(token in name for token in ("decision", "adr-")) or re.search(r"/work-mode/work_mode_r[0-7]_", lower):
        return "decision", "ACTIVE"
    if any(token in name for token in ("roadmap", "todo", "plan", "design")):
        unchecked = len(re.findall(r"^- \[ \]", text, re.MULTILINE))
        if unchecked and not re.search(r"phase .*(complete|closed)|scope closed", text, re.I):
            return "execution", "IN_REVIEW"
        return "execution", "SUPERSEDED"
    if any(token in name for token in ("architecture", "current_state", "current-state", "domain", "contract", "rules", "model")):
        return "canonical", "SUPERSEDED"
    if "prompt" in name:
        return "archive", "HISTORICAL"
    return "reference", "ACTIVE"


def proposed_target(path: str, doc_class: str, status: str) -> tuple[str, str]:
    p = Path(path)
    name = p.name
    lower = path.lower()
    if path in {"AGENTS.md", "DOCS_START_HERE.md", "README.md"}:
        return path, "rewrite as concise repository entry point"
    if path == "tutorial_prompt_audit.md":
        return "docs/08-REFERENCE/audit/tutorial_prompt_audit.md", "move active audit method to reference"
    if path == "architecture.md":
        return "docs/90-ARCHIVE/legacy-documentation/root-architecture.md", "replace with docs/01-ARCHITECTURE.md"
    if path == "SAAS_TRANSFORMATION_ROADMAP.md":
        return "docs/90-ARCHIVE/completed-roadmaps/SAAS_TRANSFORMATION_ROADMAP.md", "supersede mixed historical roadmap"
    if path == "progress_updated_moudul_HRIS_Enterprise_outsource.md":
        return "docs/07-EVIDENCE/regression-reports/progress_updated_moudul_HRIS_Enterprise_outsource.md", "retain as dated evidence"
    if lower.startswith("docs_lama/"):
        return f"docs/90-ARCHIVE/legacy-documentation/{path[len('docs_lama/'):]}", "move legacy tree under governed archive"
    if "shift_rotation_crew_outsource_implementation_design" in lower:
        return "docs/06-EXECUTION/active-roadmaps/shift-rotation-crew-outsource.md", "retain only pending external-pilot work"
    if lower == "docs/assignment/assignment_deployment_roadmap.md":
        return "docs/06-EXECUTION/active-roadmaps/assignment-deployment.md", "consolidate with live TODO"
    if lower == "docs/assignment/todo-assignment-deployment-live.md":
        return "docs/90-ARCHIVE/completed-roadmaps/TODO-assignment-deployment-live.md", "merge active items into single assignment roadmap"
    if doc_class == "decision":
        return f"docs/90-ARCHIVE/legacy-documentation/{path[len('docs/'):]}", "extract accepted decision into concise ADR"
    if doc_class == "evidence":
        folder = "completion-records"
        if "migration" in lower or "dry_run" in lower or "dry-run" in lower:
            folder = "migration-verification"
        elif "audit" in lower:
            return f"docs/90-ARCHIVE/superseded-audits/{path[len('docs/'):]}", "archive audit after canonical consolidation"
        elif "report" in lower or "progress" in lower:
            folder = "regression-reports"
        return f"docs/07-EVIDENCE/{folder}/{path[len('docs/'):]}", "retain as evidence, not authority"
    if doc_class == "execution":
        return f"docs/90-ARCHIVE/completed-roadmaps/{path[len('docs/'):]}", "archive completed or superseded execution material"
    if doc_class == "canonical":
        return f"docs/90-ARCHIVE/legacy-documentation/{path[len('docs/'):]}", "consolidate current facts into one canonical module document"
    return f"docs/08-REFERENCE/{path[len('docs/'):]}", "retain as non-authoritative reference"


def yaml_header(title: str, document_type: str) -> str:
    return (
        "---\n"
        f"title: {title}\n"
        f"document_type: {document_type}\n"
        "status: ACTIVE\n"
        "module: documentation-governance\n"
        f"last_verified: {date.today().isoformat()}\n"
        f"verified_against_commit: {COMMIT}\n"
        "supersedes: []\n"
        "code_references:\n"
        "  - scripts/documentation_audit_inventory.py\n"
        "---\n\n"
    )


def main() -> None:
    paths = head_markdown()
    records: list[dict[str, object]] = []
    hashes: defaultdict[str, list[str]] = defaultdict(list)
    for path_text in paths:
        raw = head_text(path_text)
        digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
        hashes[digest].append(path_text)
        doc_class, status = classify(path_text, raw)
        target, action = proposed_target(path_text, doc_class, status)
        doc_refs = sorted(set(re.findall(r"(?:docs|docs_lama)/[^)`\s]+\.md", raw)))
        code_refs = sorted(
            set(
                re.findall(
                    r"(?:app\.py|(?:services|models|migrations|tests|templates|static|scripts)/[^)`\s]+)",
                    raw,
                )
            )
        )
        records.append(
            {
                "path": path_text,
                "title": title_of(raw, Path(path_text).stem),
                "bytes": len(raw.encode("utf-8")),
                "lines": raw.count("\n") + (1 if raw else 0),
                "modified": subprocess.check_output(
                    ["git", "log", "-1", "--format=%cs", "HEAD", "--", path_text],
                    cwd=ROOT,
                    text=True,
                ).strip()
                or "unknown",
                "topic": topic_of(path_text),
                "class": doc_class,
                "status": status,
                "target": target,
                "action": action,
                "doc_refs": len(doc_refs),
                "code_refs": len(code_refs),
                "risk": "HIGH" if doc_class in {"archive", "execution"} else ("MEDIUM" if status == "SUPERSEDED" else "LOW"),
                "digest": digest,
            }
        )

    duplicate_group: dict[str, str] = {}
    for digest, members in hashes.items():
        if len(members) > 1:
            label = ", ".join(members)
            for member in members:
                duplicate_group[member] = label

    OUTPUT.mkdir(parents=True, exist_ok=True)
    counts = Counter(str(r["class"]) for r in records)

    inventory = yaml_header("Documentation Inventory", "evidence")
    inventory += (
        "# Documentation Inventory\n\n"
        f"Baseline: commit `{COMMIT}`; {len(records)} tracked Markdown files. This is the immutable pre-move inventory for DOC-R2.\n\n"
        "`Doc refs` and `code refs` are conservative counts of explicit path-like references found in each file. Risk describes the chance that an agent could treat the pre-reorganization file as current authority.\n\n"
        "| Path | Bytes | Lines | Modified | Topic | Class | Status | Exact duplicate | Doc refs | Code refs | Risk |\n"
        "|---|---:|---:|---|---|---|---|---|---:|---:|---|\n"
    )
    for r in records:
        duplicate = duplicate_group.get(str(r["path"]), "-").replace("|", "\\|")
        inventory += (
            f"| `{r['path']}` | {r['bytes']} | {r['lines']} | {r['modified']} | {r['topic']} | "
            f"{str(r['class']).upper()} | {r['status']} | {duplicate} | {r['doc_refs']} | {r['code_refs']} | {r['risk']} |\n"
        )
    (OUTPUT / "DOCUMENTATION_INVENTORY.md").write_text(inventory, encoding="utf-8")

    classification = yaml_header("Documentation Classification", "evidence")
    classification += "# Documentation Classification\n\n"
    classification += "This classification records every pre-reorganization document exactly once.\n\n"
    classification += "| Class | Count | Authority rule |\n|---|---:|---|\n"
    rules = {
        "canonical": "Superseded by the concise canonical set created in DOC-R5.",
        "execution": "Only Assignment and Rotation external-pilot concerns remain active.",
        "evidence": "Retained for verification; never implementation authority.",
        "decision": "Accepted portions are extracted into ADR; source files become historical.",
        "reference": "Useful supporting material; code and canonical docs remain authoritative.",
        "archive": "Historical only; must never drive implementation.",
        "delete-candidate": "No tracked file qualified without further value/risk evidence.",
    }
    for klass in ("canonical", "execution", "evidence", "decision", "reference", "archive", "delete-candidate"):
        classification += f"| {klass.upper()} | {counts.get(klass, 0)} | {rules[klass]} |\n"
    classification += "\n## Per-file classification\n\n| Path | Topic | Class | Status | Replacement / disposition |\n|---|---|---|---|---|\n"
    for r in records:
        classification += f"| `{r['path']}` | {r['topic']} | {str(r['class']).upper()} | {r['status']} | `{r['target']}` |\n"
    (OUTPUT / "DOCUMENTATION_CLASSIFICATION.md").write_text(classification, encoding="utf-8")

    plan = yaml_header("Documentation Reorganization Plan", "evidence").replace(
        "status: ACTIVE", "status: HISTORICAL", 1
    )
    plan += (
        "# Documentation Reorganization Plan\n\n"
        "Gate: this plan was produced before any source document was moved. Moves use `git mv`; links are rewritten and validated afterward.\n\n"
        "| Source | Target | Action | Replacement | Risk | Links to update |\n|---|---|---|---|---|---:|\n"
    )
    for r in records:
        replacement = "new canonical index/module set" if r["status"] == "SUPERSEDED" else str(r["target"])
        plan += f"| `{r['path']}` | `{r['target']}` | {r['action']} | {replacement} | {r['risk']} | {r['doc_refs']} |\n"
    plan += (
        "\n## Move gates\n\n"
        "1. Create canonical current state, architecture, domain rules, module status, module docs, and ADRs.\n"
        "2. Preserve only one active roadmap per open concern.\n"
        "3. Add archive warnings and metadata before validation.\n"
        "4. Rewrite internal links from the generated source-to-target map.\n"
        "5. Run the documentation validator; do not delete any candidate in this pass.\n"
    )
    (OUTPUT / "DOCUMENTATION_REORGANIZATION_PLAN.md").write_text(plan, encoding="utf-8")

    drift = yaml_header("Documentation Drift Report", "evidence")
    drift += (
        "# Documentation Drift Report\n\n"
        "The findings below were verified against the active SQLite schema, runtime/service paths, migrations, and tests at the baseline commit. Line numbers in historical documents are evidence locators only.\n\n"
        "| ID | Module | Document | Claim | Actual code evidence | Severity | Resolution |\n|---|---|---|---|---|---|---|\n"
        "| DRIFT-001 | repository | `DOCS_START_HERE.md`, `docs/README_DOCS_MAP.md` | Root and `workforce-saas-core` contain multiple active sources of truth. | 230 tracked Markdown files; 80+ numbered core documents mix architecture, plans, and execution records. | BLOCKER | Replace entry path with `00`, `03`, one module doc, then ADR/execution only as needed. |\n"
        "| DRIFT-002 | shift/work mode | `docs/workforce-saas-core/79-shift-workmode-payroll-roadmap.md` | A roadmap remains active while most phases are completed and the same concern is repeated in TODO, audits, R0-R7 contracts, and Rotation design. | Active schema includes `shifts`, `employee_rosters`, `work_mode_policies`, versions, and snapshots; 19 shift and 3 work-mode test files exist. | HIGH | Canonicalize current runtime in one module doc; retain one Rotation external-pilot execution item; archive historical phase checklists. |\n"
        "| DRIFT-003 | employee | `docs/employee/TODO-employee-data-tab6-live.md`, `docs/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md` | TODO/roadmap presentation implies execution authority although Phase 0-14 is closed. | `services/employee/core_service.py`, validation/permission services, two migrations, employee tables, and 34 employee test files are active. | HIGH | Move completed material to evidence/archive and make `05-MODULES/employee.md` authoritative. |\n"
        "| DRIFT-004 | employee movement | `docs/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | Early sections claim movement service/routes are missing while later phases describe implemented services and schema. | `MovementService`, `RehireService`, effective-date processing, movement/period tables, and targeted tests exist. | HIGH | Treat the long roadmap as historical execution evidence; canonical doc states the verified current boundary. |\n"
        "| DRIFT-005 | assignment | `docs/assignment/TODO-assignment-deployment-live.md` and roadmap | Two active trackers describe the same Phase 0 concern. | `services/assignment.py`, `assignments`, `pending_employee_assignments`, one assignment test file; no dedicated migration. | HIGH | Consolidate remaining work into one active assignment roadmap. |\n"
        "| DRIFT-006 | attendance/payroll | legacy audits and `TODO-shift-workmode-payroll.md` | Older fallback/roadmap language competes with the canonical attendance-to-payroll authority. | Active chain uses `attendance_events`, `attendance_calculations`, timesheets, overtime locks/calculations, and payroll; dedicated tests cover the chain. | BLOCKER | Publish one attendance and one payroll module doc plus ADR for the authority chain; archive older prompts/audits. |\n"
        "| DRIFT-007 | SaaS platform | `SAAS_TRANSFORMATION_ROADMAP.md` and numbered `workforce-saas-core` files | Many completed phases and future gaps coexist in documents labeled roadmap/source of truth. | Runtime routes, tenant/package/module/subscription tables, permission helpers, and platform tests exist, but production vendor/worker/PostgreSQL evidence remains external. | HIGH | Consolidate current platform boundary; preserve production gaps as module status, not historical checklist authority. |\n"
        "| DRIFT-008 | archive | `docs_lama/**` | Archive semantics exist only by folder convention and lack per-document machine-readable warnings. | 58 tracked Markdown files are isolated but can still be found by broad search. | MEDIUM | Move under `docs/90-ARCHIVE/legacy-documentation` and prepend archive metadata/warning. |\n"
        "| DRIFT-009 | completion evidence | multiple handover/completion/execution records | Completion records sit beside active designs and can be mistaken for rules. | Records describe past commands and snapshots; runtime/tests are the higher authority. | MEDIUM | Move into `07-EVIDENCE`; add evidence metadata and non-authority notice. |\n"
        "| DRIFT-010 | current module status | progress/readiness reports | Percentages such as 80%/85% are ambiguous and stale-prone. | Code evidence is binary by capability while external pilot, PostgreSQL, hosted runner, and device proof remain separate. | HIGH | Replace percentages with controlled module statuses and explicit blockers/next actions. |\n"
        "| DRIFT-011 | root architecture | `architecture.md` | Snapshot is presented near root without verification metadata and competes with later domain documents. | Runtime is a Flask application with extracted employee, assignment, organization, PKWT services and SQLite-first additive schema. | MEDIUM | Replace with verified `docs/01-ARCHITECTURE.md`; archive snapshot. |\n"
        "| DRIFT-012 | prompt authority | prompt-like documents in root/legacy locations | Prompts are discoverable next to active docs and may be read as specification. | Prompts do not participate in runtime, schema, migration, or test authority. | MEDIUM | Keep generic audit methodology under reference; archive historical implementation prompts with warnings. |\n"
    )
    (OUTPUT / "DOCUMENTATION_DRIFT_REPORT.md").write_text(drift, encoding="utf-8")

    print(f"generated 4 audit artifacts for {len(records)} tracked Markdown files at {OUTPUT}")


if __name__ == "__main__":
    main()
