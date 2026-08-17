from __future__ import annotations

import re
from pathlib import Path

import app as presensi


TEXT_SUFFIXES = {".py", ".js", ".html", ".md", ".sql", ".sh", ".cmd"}


def _active_text_files(root: Path):
    entries = (
        root / "app.py",
        root / "services",
        root / "migrations",
        root / "scripts",
        root / "templates",
        root / "static",
        root / "tests",
        root / "docs" / "00-CURRENT_STATE.md",
        root / "docs" / "03-MODULE_STATUS.md",
        root / "docs" / "04-DECISIONS",
        root / "docs" / "05-MODULES",
        root / "docs" / "06-EXECUTION",
        root / "docs" / "08-REFERENCE",
    )
    for entry in entries:
        candidates = (entry,) if entry.is_file() else entry.rglob("*")
        for candidate in candidates:
            if not candidate.is_file() or candidate.suffix.lower() not in TEXT_SUFFIXES:
                continue
            if "90-ARCHIVE" in candidate.parts or "__pycache__" in candidate.parts:
                continue
            yield candidate


def test_phase65_active_sources_have_zero_legacy_naming_residue():
    root = Path(presensi.__file__).resolve().parent
    legacy_pattern = re.compile(
        ("tu" + "kar") + r"[\s_-]*" + ("ja" + "ga"),
        re.IGNORECASE,
    )
    offenders = []
    for path in _active_text_files(root):
        if legacy_pattern.search(path.read_text(encoding="utf-8")):
            offenders.append(str(path.relative_to(root)))
    assert offenders == []


def test_phase65_canonical_feature_and_document_contract():
    root = Path(presensi.__file__).resolve().parent
    old_roadmap = root / "docs/06-EXECUTION/active-roadmaps" / (
        "tu" + "kar-" + "ja" + "ga.md"
    )
    assert not old_roadmap.exists()
    assert (root / "docs/06-EXECUTION/active-roadmaps/duty-coverage.md").exists()

    assert presensi.DUTY_COVERAGE_FEATURE_FLAG == "duty_coverage"
    assert presensi.DUTY_COVERAGE_ENABLED_CONFIG == "DUTY_COVERAGE_ENABLED"
    assert (
        presensi.DUTY_COVERAGE_TENANT_SETTING
        == "independent_feature_duty_coverage"
    )
    assert presensi.INDEPENDENT_FEATURE_SPECS["duty_coverage"] == {
        "config_key": "DUTY_COVERAGE_ENABLED",
        "tenant_setting": "independent_feature_duty_coverage",
    }

    owner_template = (
        root / "templates/dashboard/owner_console.html"
    ).read_text(encoding="utf-8")
    assert 'data-feature-key="duty_coverage"' in owner_template
    assert 'value="duty_coverage"' in owner_template
