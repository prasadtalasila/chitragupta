import json

from tests.core.corpus.test_discover import GRAPH

from chitragupta.core.corpus.discover import _groups
from tests.conftest import REPO_ROOT

CASES_PATH = REPO_ROOT / "tests" / "core" / "corpus" / "cases" / "cut_cases.json"


def cases() -> list:
    return json.loads(CASES_PATH.read_text(encoding="utf-8"))["cases"]


class TestSharedCases:
    def test_every_shared_cut_case_matches(self):
        rows = cases()
        assert len(rows) >= 5  # non-vacuity
        for row in rows:
            cut = _groups.cut_tree(row["hierarchy"], row["topics"], row["threshold"])
            got = [{"label": g["label"], "members": g["members"]} for g in cut["groups"]]
            assert got == row["expected_groups"], row["name"]

    def test_every_shared_target_case_matches(self):
        targeted = [row for row in cases() if "target" in row]
        assert len(targeted) >= 3  # non-vacuity
        for row in targeted:
            got = _groups.threshold_for_groups(row["hierarchy"], row["topics"], row["target"])
            assert got == row["expected_threshold"], row["name"]


def grouped_graph() -> dict:
    graph = json.loads(json.dumps(GRAPH))
    graph["topics"][0]["size"] = 2
    graph["topics"][1]["size"] = 3
    graph["hierarchy"] = [
        {"id": "node-0", "a": "digital twin", "b": "machine learning", "distance": 0.31}
    ]
    return graph


class TestBuildGroups:
    def test_the_reached_count_is_honest(self):
        data = _groups.build_groups(grouped_graph(), 1)
        assert data == {
            "target": 1,
            "reached": 1,
            "threshold": 0.31,
            "groups": [
                {"label": "machine learning +1", "members": ["digital twin", "machine learning"]}
            ],
        }

    def test_an_unreachable_target_says_what_it_reached(self):
        data = _groups.build_groups(grouped_graph(), 5)
        assert data["target"] == 5
        assert data["reached"] == 2
        prose = _groups.render_groups(data)
        assert "asked for 5" in prose

    def test_a_reached_target_needs_no_apology(self):
        prose = _groups.render_groups(_groups.build_groups(grouped_graph(), 1))
        assert "asked for" not in prose
        assert "machine learning +1" in prose
        assert "  digital twin" in prose
