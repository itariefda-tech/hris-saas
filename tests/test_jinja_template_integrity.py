import ast
import re
import sys
from collections import Counter
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES_ROOT = ROOT / "templates"
PYTHON_ROOTS = [ROOT / "app.py"]


@pytest.fixture()
def flask_app(tmp_path, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-jinja-integrity")
    monkeypatch.setattr(presensi, "DB_PATH", str(tmp_path / "jinja-integrity.db"))
    return presensi.create_app()


def _template_name(path: Path) -> str:
    return path.relative_to(TEMPLATES_ROOT).as_posix()


def _render_template_references() -> set[str]:
    refs: set[str] = set()
    for path in PYTHON_ROOTS:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func_name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
            if func_name != "render_template" or not node.args:
                continue
            first_arg = node.args[0]
            if isinstance(first_arg, ast.Constant) and isinstance(first_arg.value, str):
                refs.add(first_arg.value)
    return refs


def _jinja_template_references() -> set[str]:
    refs: set[str] = set()
    pattern = re.compile(r"{%\s*(?:extends|include|import|from)\s+['\"]([^'\"]+)['\"]")
    for path in TEMPLATES_ROOT.rglob("*.html"):
        refs.update(pattern.findall(path.read_text(encoding="utf-8")))
    return refs


def test_static_jinja_url_for_endpoints_exist(flask_app):
    endpoints = {rule.endpoint for rule in flask_app.url_map.iter_rules()}
    missing: list[str] = []
    pattern = re.compile(r"url_for\(\s*['\"]([^'\"]+)['\"]")

    for path in TEMPLATES_ROOT.rglob("*.html"):
        template = _template_name(path)
        for endpoint in pattern.findall(path.read_text(encoding="utf-8")):
            if endpoint not in endpoints:
                missing.append(f"{template}: {endpoint}")

    assert missing == []


def test_static_template_references_exist_and_are_not_orphaned():
    all_templates = {_template_name(path) for path in TEMPLATES_ROOT.rglob("*.html")}
    referenced = _render_template_references() | _jinja_template_references()

    missing = sorted(ref for ref in referenced if ref.endswith(".html") and ref not in all_templates)
    orphans = sorted(all_templates - referenced)

    assert missing == []
    assert orphans == []


def test_static_render_template_literals_have_template_files():
    all_templates = {_template_name(path) for path in TEMPLATES_ROOT.rglob("*.html")}
    missing = sorted(ref for ref in _render_template_references() if ref not in all_templates)

    assert missing == []


def test_flask_rule_method_pairs_are_unique(flask_app):
    pairs: list[tuple[str, str]] = []
    for rule in flask_app.url_map.iter_rules():
        for method in sorted(rule.methods - {"HEAD", "OPTIONS"}):
            pairs.append((rule.rule, method))

    duplicates = sorted(pair for pair, count in Counter(pairs).items() if count > 1)

    assert duplicates == []
