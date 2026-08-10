from pathlib import Path

from scripts.validate_docs import validate_repository


def test_repository_documentation_governance_is_valid():
    root = Path(__file__).resolve().parents[1]

    assert validate_repository(root) == []

