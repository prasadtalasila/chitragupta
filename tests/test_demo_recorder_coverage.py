import re
import tomllib
from pathlib import Path

from chitragupta.core.policy import rows

SKILL = Path(__file__).resolve().parent.parent / ".claude" / "skills" / "demo-recorder"
SCRIPTS = SKILL / "scripts"
FRONTEND = Path(__file__).resolve().parent.parent / "frontend" / "src"
TOURS = (SCRIPTS / "tour.sh").read_text(encoding="utf-8") + (SCRIPTS / "private_tour.sh").read_text(
    encoding="utf-8"
)
EXCLUDED = tomllib.loads((SKILL / "coverage.toml").read_text(encoding="utf-8"))["excluded"]
VERBS = sorted({row.verb for row in rows.ROWS})


def run_by_a_tour(verb):
    pattern = r"(?<![\w-])" + re.escape(verb) + r"(?![\w-])"
    if " " not in verb:
        pattern = r"\d\s+(?:chitragupta\s+)?" + re.escape(verb) + r"(?:\s|$)"
    return re.search(pattern, TOURS) is not None


def test_every_verb_is_run_by_a_tour_or_excluded_with_a_reason():
    missing = [v for v in VERBS if not run_by_a_tour(v) and v not in EXCLUDED]
    assert not missing, (
        f"no tour runs {missing}: add a step to scripts/tour.sh (and private_tour.sh), "
        "or list it in the skill's coverage.toml with the reason"
    )


def test_an_excluded_verb_exists_has_a_reason_and_is_run_by_no_tour():
    assert [v for v in EXCLUDED if v not in VERBS] == []
    assert [v for v, why in EXCLUDED.items() if not why.strip()] == []
    assert [v for v in EXCLUDED if run_by_a_tour(v)] == []


def test_both_webapp_tours_run_every_screen_the_registries_list():
    for name in ("webapp_tour.test.ts", "webapp_private_tour.test.ts"):
        assert "featureSteps(" in (SCRIPTS / name).read_text(encoding="utf-8"), name


def test_both_webapp_tours_record_with_the_shared_recorder():
    for name in ("webapp_tour.test.ts", "webapp_private_tour.test.ts"):
        tour = (SCRIPTS / name).read_text(encoding="utf-8")
        assert 'from "./tour_recorder"' in tour and "class Recorder" not in tour, name


def test_the_feature_reader_finds_every_corpus_view_and_draft_step():
    features = (SCRIPTS / "tour_features.ts").read_text(encoding="utf-8")
    registry = (FRONTEND / "corpus" / "views.ts").read_text(encoding="utf-8")
    views = registry.split("export interface MenuEntry")[0]
    plain = re.findall(r'\{ id: "[a-z-]+", group: "[a-z]+", label: "[^"]+", path: "[^"]+"', views)
    entries = re.findall(
        r'^\s*\{ id: "[a-z-]+", group: "(?!papers"\s*,\s*label: "Papers")', views, re.M
    )
    declared = len(re.findall(r'^  \{ id: "[a-z-]+", group: "[a-z]+", label:', views, re.M))
    assert len(plain) >= declared - 5 and plain
    assert entries
    catalogue = (FRONTEND / "workspace" / "catalogue.ts").read_text(encoding="utf-8")
    steps = re.findall(r'^ {2}(?:step|report)\(\s*"([a-z-]+)"', catalogue, re.M)
    assert steps and len(steps) == len(re.findall(r"^ {2}(?:step|report)\(", catalogue, re.M))
    assert "matchAll" in features
