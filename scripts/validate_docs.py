"""Lightweight documentation governance validator.

Usage: ``python scripts/validate_docs.py``
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote


REQUIRED_ACTIVE_METADATA = {
    "title",
    "document_type",
    "status",
    "module",
    "last_verified",
    "verified_against_commit",
    "supersedes",
    "code_references",
}
VALID_DOCUMENT_STATUS = {
    "ACTIVE",
    "DRAFT",
    "IN_REVIEW",
    "SUPERSEDED",
    "DEPRECATED",
    "HISTORICAL",
    "ARCHIVED",
}
FORBIDDEN_ACTIVE_IDENTIFIERS = {
    "docs_lama/": "legacy documentation path",
    "official_calculation_source: legacy_attendance": "legacy Payroll authority",
    "rotation_schedule_authority": "parallel schedule authority",
    "global_tenant_fallback": "tenant-unsafe fallback",
}
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
CODE_PATH_RE = re.compile(r"`((?:docs|DOCS_START_HERE\.md|README\.md|AGENTS\.md)[^`\s]*\.md)`")


def markdown_files(root: Path) -> list[Path]:
    values = list(root.glob("*.md"))
    values.extend((root / "docs").rglob("*.md"))
    return sorted({path.resolve() for path in values if path.exists()})


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return {}, normalized
    end = normalized.find("\n---\n", 4)
    if end < 0:
        return {}, normalized
    header = normalized[4:end]
    metadata: dict[str, str] = {}
    for line in header.splitlines():
        match = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):(?:\s*(.*))?$", line)
        if match:
            metadata[match.group(1)] = (match.group(2) or "").strip().strip('"')
    return metadata, normalized[end + 5 :]


def frontmatter_list(text: str, key: str) -> list[str]:
    normalized = text.replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return []
    end = normalized.find("\n---\n", 4)
    if end < 0:
        return []
    lines = normalized[4:end].splitlines()
    values: list[str] = []
    collecting = False
    for line in lines:
        if re.match(rf"^{re.escape(key)}:\s*", line):
            collecting = True
            continue
        if collecting and re.match(r"^[A-Za-z_][A-Za-z0-9_-]*:", line):
            break
        if collecting:
            match = re.match(r"^\s+-\s+(.+?)\s*$", line)
            if match:
                values.append(match.group(1).strip('"'))
    return values


def path_label(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def resolve_link(root: Path, source: Path, target: str) -> Path | None:
    value = target.strip().split()[0].strip("<>")
    if not value or value.startswith(("#", "http://", "https://", "file://", "mailto:", "tel:", "data:")):
        return None
    value = unquote(value.split("#", 1)[0]).replace("\\", "/")
    if not value:
        return None
    if value.startswith(("docs/", "README.md", "DOCS_START_HERE.md", "AGENTS.md")):
        return (root / value).resolve()
    return (source.parent / value).resolve()


def validate_repository(root: Path) -> list[str]:
    root = root.resolve()
    errors: list[str] = []
    files = markdown_files(root)
    canonical_modules: defaultdict[str, list[str]] = defaultdict(list)
    active_concerns: defaultdict[str, list[str]] = defaultdict(list)

    for path in files:
        label = path_label(path, root)
        text = path.read_text(encoding="utf-8", errors="replace")
        metadata, body = parse_frontmatter(text)
        doc_type = metadata.get("document_type", "").lower()
        status = metadata.get("status", "")

        if label.startswith("docs/") and not metadata:
            errors.append(f"{label}: documentation file missing frontmatter metadata")
        if doc_type in {"canonical", "execution", "decision"}:
            missing = sorted(REQUIRED_ACTIVE_METADATA - metadata.keys())
            if missing:
                errors.append(f"{label}: missing active metadata: {', '.join(missing)}")
            for code_reference in frontmatter_list(text, "code_references"):
                if not (root / Path(code_reference)).exists():
                    errors.append(f"{label}: missing code reference {code_reference!r}")
        if metadata and status and status not in VALID_DOCUMENT_STATUS:
            errors.append(f"{label}: invalid document status {status!r}")

        if label.startswith("docs/05-MODULES/") and path.name != "README.md":
            if doc_type != "canonical" or status != "ACTIVE":
                errors.append(f"{label}: module authority must be ACTIVE canonical")
            module = metadata.get("module", "")
            if module:
                canonical_modules[module].append(label)

        if doc_type == "execution" and status in {"ACTIVE", "IN_REVIEW"}:
            concern = metadata.get("concern")
            if label != "docs/06-EXECUTION/README.md":
                if not concern:
                    errors.append(f"{label}: active execution document missing concern")
                else:
                    active_concerns[concern].append(label)

        if status == "SUPERSEDED" and not metadata.get("superseded_by"):
            errors.append(f"{label}: SUPERSEDED document missing superseded_by")
        if label.startswith("docs/90-ARCHIVE/"):
            if metadata.get("document_type") != "archive":
                errors.append(f"{label}: archive document_type must be archive")
            if metadata.get("historical_only") != "true":
                errors.append(f"{label}: archive missing historical_only: true")
            if metadata.get("do_not_use_for_implementation") != "true":
                errors.append(f"{label}: archive missing do_not_use_for_implementation: true")

        if doc_type in {"canonical", "execution", "reference", "decision"} and status in {"ACTIVE", "IN_REVIEW"}:
            lower_body = body.lower()
            for identifier, reason in FORBIDDEN_ACTIVE_IDENTIFIERS.items():
                if identifier.lower() in lower_body:
                    errors.append(f"{label}: active body references forbidden {reason}: {identifier}")

        targets = [match.group(1) for match in LINK_RE.finditer(text)]
        if label in {"AGENTS.md", "docs/03-MODULE_STATUS.md"}:
            targets.extend(match.group(1) for match in CODE_PATH_RE.finditer(text))
        for target in targets:
            resolved = resolve_link(root, path, target)
            if resolved is not None and not resolved.exists():
                errors.append(f"{label}: broken internal link {target!r}")

    for module, labels in canonical_modules.items():
        if len(labels) > 1:
            errors.append(f"module {module}: duplicate canonical documents: {', '.join(labels)}")
    if "project-workspace" in canonical_modules:
        errors.append(
            "module project-workspace: excluded WIP must remain execution material, not canonical"
        )
    for concern, labels in active_concerns.items():
        if len(labels) > 1:
            errors.append(f"concern {concern}: duplicate active roadmaps: {', '.join(labels)}")

    expected_modules = {
        "saas-platform",
        "organization",
        "employee",
        "assignment",
        "shift-work-mode",
        "attendance",
        "leave",
        "timesheet-overtime",
        "payroll",
        "pkwt",
        "reporting",
        "patrol-ops",
    }
    missing_modules = sorted(expected_modules - canonical_modules.keys())
    if missing_modules:
        errors.append(f"missing canonical module documents: {', '.join(missing_modules)}")

    readme_path = root / "README.md"
    readme = readme_path.read_text(encoding="utf-8")
    for match in LINK_RE.finditer(readme):
        if "docs/90-ARCHIVE/" in match.group(1):
            errors.append("README.md: root README must not link archive as active documentation")

    required_agent_paths = {
        "docs/00-CURRENT-APPLICATION-MAP.md",
        "docs/00-CURRENT_STATE.md",
        "docs/03-MODULE_STATUS.md",
        "docs/05-MODULES/",
        "docs/04-DECISIONS/",
    }
    agents = (root / "AGENTS.md").read_text(encoding="utf-8")
    for required in sorted(required_agent_paths):
        if required not in agents:
            errors.append(f"AGENTS.md: required reading path missing: {required}")

    return sorted(set(errors))


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    errors = validate_repository(root)
    if errors:
        print(f"documentation validation failed: {len(errors)} violation(s)")
        for error in errors:
            print(f"- {error}")
        return 1
    count = len(markdown_files(root))
    print(f"documentation validation passed: {count} Markdown files")
    print("broken links=0 duplicate module authority=0 duplicate active roadmap=0 metadata violations=0 stale active references=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
