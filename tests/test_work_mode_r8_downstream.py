import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as hris


def test_r8_downstream_contract_keeps_official_modes_distinct():
    base = {"work_mode_policy_version_id": 91}
    onsite = hris._work_mode_downstream_contract({**base, "work_mode": "ONSITE"})
    remote = hris._work_mode_downstream_contract({**base, "work_mode": "REMOTE"})
    visit = hris._work_mode_downstream_contract({**base, "work_mode": "CLIENT_VISIT"})

    assert onsite["category"] == "onsite"
    assert remote["category"] == "remote"
    assert visit["category"] == "client_visit"
    assert {onsite["label"], remote["label"], visit["label"]} == {"Office", "Remote", "Visit"}
    assert all(item["valid"] for item in (onsite, remote, visit))


def test_r8_legacy_modes_are_explicit_read_only_categories():
    mobile = hris._work_mode_downstream_contract(
        {"work_mode": "MOBILE", "work_mode_policy_version_id": 7}
    )
    hybrid = hris._work_mode_downstream_contract(
        {"work_mode": "HYBRID", "work_mode_policy_version_id": 8}
    )

    assert mobile["category"] == "legacy_mobile"
    assert hybrid["category"] == "legacy_hybrid"
    assert mobile["legacy_read_only"] is True
    assert hybrid["legacy_read_only"] is True


def test_r8_missing_mode_does_not_silently_become_onsite():
    contract = hris._work_mode_downstream_contract({})

    assert contract["key"] is None
    assert contract["category"] == "unknown"
    assert contract["label"] == "Unknown"
    assert contract["valid"] is False


def test_r8_calculation_snapshot_shape_can_be_reused_downstream():
    calculation = {
        "work_mode_key": "CLIENT_VISIT",
        "work_plan_snapshot": {
            "work_mode": "CLIENT_VISIT",
            "work_mode_policy_id": 12,
            "work_mode_policy_version_id": 13,
        },
    }

    contract = hris._work_mode_downstream_contract(calculation)

    assert contract["key"] == "CLIENT_VISIT"
    assert contract["label"] == "Visit"
    assert contract["policy_id"] == 12
    assert contract["policy_version_id"] == 13
    assert contract["contract_version"] == "work_mode_downstream.v1"
