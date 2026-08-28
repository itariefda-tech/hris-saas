from pathlib import Path


def test_policy_list_columns_match_the_content_density():
    stylesheet = (
        Path(__file__).resolve().parents[1] / "static/css/dashboard.css"
    ).read_text(encoding="utf-8")

    assert ".policy-list-table th:nth-child(1),\n.policy-list-table td:nth-child(1){\n  width:16%;" in stylesheet
    assert ".policy-list-table th:nth-child(2),\n.policy-list-table td:nth-child(2){\n  width:23%;" in stylesheet
    assert ".policy-list-table th:nth-child(3),\n.policy-list-table td:nth-child(3){\n  width:19%;" in stylesheet
    assert ".policy-list-table th:nth-child(4),\n.policy-list-table td:nth-child(4){\n  width:32%;" in stylesheet
    assert ".policy-list-table th:nth-child(5),\n.policy-list-table td:nth-child(5){\n  width:10%;\n  text-align:center;" in stylesheet
    assert ".policy-list-table th:nth-child(6)" not in stylesheet
