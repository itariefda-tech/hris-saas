"""Apply the audited Markdown source-to-target reorganization.

Run once after the DOC-R2 through DOC-R6 reports exist. The operation uses
``git mv`` for tracked files, prepends machine-readable governance metadata,
and rewrites exact repository-path references. It does not touch application
business logic.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from documentation_audit_inventory import ROOT, classify, proposed_target, rel, title_of, topic_of, tracked_markdown


COMMIT = subprocess.check_output(
    ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True
).strip()
DATE = "2026-08-10"

ROOT_KEEP = {"AGENTS.md", "DOCS_START_HERE.md", "README.md"}
CANONICAL_BY_TOPIC = {
    "repository": "docs/00-CURRENT_STATE.md",
    "saas-platform": "docs/05-MODULES/saas-platform.md",
    "organization": "docs/05-MODULES/organization.md",
    "employee": "docs/05-MODULES/employee.md",
    "assignment": "docs/05-MODULES/assignment.md",
    "shift-work-mode": "docs/05-MODULES/shift-work-mode.md",
    "attendance": "docs/05-MODULES/attendance.md",
    "payroll": "docs/05-MODULES/payroll.md",
    "timesheet": "docs/05-MODULES/timesheet-overtime.md",
    "overtime": "docs/05-MODULES/timesheet-overtime.md",
    "pkwt": "docs/05-MODULES/pkwt.md",
    "reporting": "docs/05-MODULES/reporting.md",
    "patrol-ops": "docs/05-MODULES/patrol-ops.md",
    "security": "docs/05-MODULES/saas-platform.md",
    "integration": "docs/01-ARCHITECTURE.md",
    "ui-ux": "docs/08-REFERENCE/ui-ux/UI_UX_DEFAULT_ADMIN_DASHBOARD_RULES.md",
}


def target_override(source: str, target: str, doc_class: str) -> str:
    if source == "docs/README_DOCS_MAP.md":
        return "docs/90-ARCHIVE/legacy-documentation/README_DOCS_MAP.md"
    if source == "docs/workforce-saas-core/README_WORKFORCE.md":
        return "docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/README_WORKFORCE.md"
    if source.startswith("docs/workforce-saas-core/") and doc_class == "reference":
        return f"docs/90-ARCHIVE/legacy-documentation/{source[len('docs/'):]}"
    if source == "docs/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md":
        return "docs/90-ARCHIVE/completed-roadmaps/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md"
    if source in {
        "docs/assignment/ASSIGNMENT_DEPLOYMENT_ROADMAP.md",
        "docs/assignment/TODO-assignment-deployment-live.md",
    }:
        return f"docs/90-ARCHIVE/completed-roadmaps/assignment/{Path(source).name}"
    return target


def metadata_for(path: Path, original: str, doc_class: str, status: str) -> str:
    raw = path.read_text(encoding="utf-8", errors="replace")
    if raw.startswith("---\n") or raw.startswith("---\r\n"):
        return raw
    title = title_of(raw, path.stem)
    topic = topic_of(original)
    target = rel(path)
    if target.startswith("docs/90-ARCHIVE/"):
        doc_type = "archive"
        doc_status = "ARCHIVED" if original.startswith("docs_lama/") else "SUPERSEDED"
        replacement = CANONICAL_BY_TOPIC.get(topic, "docs/00-CURRENT_STATE.md")
        header = (
            "---\n"
            f"title: {json.dumps(title, ensure_ascii=False)}\n"
            "document_type: archive\n"
            f"status: {doc_status}\n"
            f"superseded_by: {replacement}\n"
            "historical_only: true\n"
            "do_not_use_for_implementation: true\n"
            "---\n\n"
            "> Historical only. This document is not current implementation authority.\n\n"
        )
        if "prompt" in original.lower():
            header += "> This document is a historical implementation prompt. It is not a current specification. Do not use it as implementation authority.\n\n"
        return header + raw
    if target.startswith("docs/07-EVIDENCE/"):
        return (
            "---\n"
            f"title: {json.dumps(title, ensure_ascii=False)}\n"
            "document_type: evidence\n"
            "status: HISTORICAL\n"
            f"module: {topic}\n"
            f"last_verified: {DATE}\n"
            f"verified_against_commit: {COMMIT}\n"
            "authority: evidence-only\n"
            "---\n\n"
            "> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.\n\n"
            + raw
        )
    if target.startswith("docs/08-REFERENCE/"):
        return (
            "---\n"
            f"title: {json.dumps(title, ensure_ascii=False)}\n"
            "document_type: reference\n"
            "status: ACTIVE\n"
            f"module: {topic}\n"
            f"last_verified: {DATE}\n"
            f"verified_against_commit: {COMMIT}\n"
            "supersedes: []\n"
            "code_references: []\n"
            "---\n\n"
            "> Reference only. Canonical module documentation and accepted ADRs take precedence.\n\n"
            + raw
        )
    return raw


def main() -> None:
    sources = tracked_markdown()
    mapping: dict[str, str] = {}
    classifications: dict[str, tuple[str, str]] = {}

    for source_path in sources:
        source = rel(source_path)
        if source in ROOT_KEEP:
            continue
        raw = source_path.read_text(encoding="utf-8", errors="replace")
        doc_class, status = classify(source, raw)
        target, _ = proposed_target(source, doc_class, status)
        target = target_override(source, target, doc_class)
        if target == source:
            continue
        target_path = ROOT / target
        if target_path.exists():
            raise RuntimeError(f"target already exists: {target}")
        target_path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "mv", "--", source, target], cwd=ROOT, check=True)
        mapping[source] = target
        classifications[target] = (doc_class, status)

    for target, (doc_class, status) in classifications.items():
        path = ROOT / target
        original = next(source for source, moved in mapping.items() if moved == target)
        path.write_text(metadata_for(path, original, doc_class, status), encoding="utf-8")

    markdown = list((ROOT / "docs").rglob("*.md")) + [
        ROOT / name for name in ROOT_KEEP if (ROOT / name).exists()
    ]
    ordered_mapping = sorted(mapping.items(), key=lambda item: len(item[0]), reverse=True)
    for path in markdown:
        raw = path.read_text(encoding="utf-8", errors="replace")
        updated = raw
        for source, target in ordered_mapping:
            updated = updated.replace(source, target)
            updated = updated.replace(source.replace("/", "\\"), target.replace("/", "\\"))
        if updated != raw:
            path.write_text(updated, encoding="utf-8")

    print(f"moved {len(mapping)} tracked documents and added governance metadata")


if __name__ == "__main__":
    main()
