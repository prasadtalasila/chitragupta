import json
import os
import shutil
import subprocess
import threading

import pytest

from chitragupta.core import config, verdicts
from chitragupta.core.draft import dossier, spec
from chitragupta.webapp import book, drafts, review
from tests.conftest import REPO_ROOT, run_python
from tests.document_schemas import mismatch
from tests.webapp._papers import KEYS, SAMPLE, write
from tests.webapp._tree import freeze, tree_state
from tests.webapp.conftest import AUTH

CLI_TIMEOUT = 120

STATUS = "/api/draft/dossier/status"
OUTLINE = "/api/draft/dossier/outline"
GATE = "/api/draft/gate"
SYNTHESIS = "/api/review/synthesis"
SPEC_STATUS = "/api/draft/spec/status"
SPEC_SHOW = "/api/draft/spec/show"
UNIT_STATUS = "/api/draft/unit/status"

SURVEY = "content/drafts/dt-overview/survey.md"
TUTORIAL = "content/drafts/dt-overview/staleness-tutorial.md"
CHAPTER = "content/drafts/dt-overview/staleness-chapter.md"
TRUST = "content/drafts/dt-overview/trust-chapter.tex"
OUTLINED = "content/drafts/outlined.md"
PAPER = "content/drafts/paper.md"
BOOK = "content/drafts/twin-basics"
UNSIGNED = "content/drafts/unsigned"
BROKEN = "content/drafts/broken"
BOOK_TEX = "content/rendered/twin-basics/book.tex"

STEPS_DRAFTS = [SURVEY, TUTORIAL, CHAPTER, TRUST, OUTLINED, PAPER]


@pytest.fixture
def project(isolated_config, monkeypatch, tmp_path):
    shutil.copyfile(REPO_ROOT / "config.toml", tmp_path / "config.toml")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path.resolve())
    monkeypatch.chdir(tmp_path)
    for name in ("drafts", "dossiers", "review", "rendered", "specs"):
        shutil.copytree(SAMPLE / "content" / name, config.CONTENT_DIR / name)
    outlined = tmp_path / OUTLINED
    outlined.write_text("# Outlined\n\n## Failure modes\n\ntext\n", encoding="utf-8")
    dossier.init(outlined, "survey", outline=True)
    (dossier.dossier_dir(outlined) / "outline.md").write_text(
        "## Failure modes\n\nbrief: text\n\nqueries:\n- drift\n", encoding="utf-8"
    )
    paper = tmp_path / PAPER
    paper.write_text("# Paper\n\n## One\n\ntext\n", encoding="utf-8")
    dossier.init(paper, "research-paper")
    shutil.copytree(config.SPECS_DIR / "twin-basics", config.SPECS_DIR / "unsigned")
    (config.SPECS_DIR / "unsigned" / "signoff.md").unlink()
    shutil.copytree(config.DRAFTS_DIR / "twin-basics", config.DRAFTS_DIR / "unsigned")
    spec.spec_path(tmp_path / BROKEN).parent.mkdir(parents=True)
    spec.spec_path(tmp_path / BROKEN).write_text("# Book\n\n## Part I\n", encoding="utf-8")
    return tmp_path


@pytest.fixture
def papers(project):
    write(KEYS)
    return project


def _cli(root, *argv):
    env = {**os.environ, "CHITRAGUPTA_PROJECT": str(root), "BIB_FILE": str(config.BIB_FILE_PATH)}
    env.pop("CHITRAGUPTA_GATE_CALLER", None)
    done = run_python(
        "-m", *argv, "--json", cwd=root, env=env, stdin=subprocess.DEVNULL, timeout=CLI_TIMEOUT
    )
    return done.returncode, json.loads(done.stdout)


def _get(client, path, params):
    return client.get(path, params=params, headers=AUTH)


def _verdict(document):
    if document["verb"] != "draft dossier status":
        return verdicts.exit_code(document["verb"], document)
    (entry,) = document["dossiers"]
    return 0 if (config.PROJECT_ROOT / entry["dossier"]).is_dir() else 1


def _same(response, cli, schema):
    code, document = cli
    assert response.json() == document
    if response.status_code == 200:
        assert code == _verdict(document)
    else:
        assert code == document["refusal"]["exit_code"]
    name = schema if response.status_code == 200 else "refusal"
    assert mismatch(response.json(), name) is None
    return document


def _draft_cases():
    return [
        *(
            (STATUS, {"draft": d, "steps": "true"}, ["dossier", "status", d, "--steps"])
            for d in STEPS_DRAFTS
        ),
        (
            OUTLINE,
            {"draft": OUTLINED, "check": "true"},
            ["dossier", "outline", OUTLINED, "--check"],
        ),
        (OUTLINE, {"draft": OUTLINED}, ["dossier", "outline", OUTLINED]),
        (OUTLINE, {"draft": SURVEY, "check": "true"}, ["dossier", "outline", SURVEY, "--check"]),
        *((GATE, {"draft": d}, ["gate", d]) for d in (SURVEY, TRUST, OUTLINED)),
        (GATE, {"book": UNSIGNED}, ["gate", "content/rendered/unsigned/book.tex"]),
    ]


def _book_cases():
    return [
        *(
            (SPEC_STATUS, {"book": b, "pipeline": "true"}, ["spec", "status", b, "--pipeline"])
            for b in (BOOK, UNSIGNED, BROKEN)
        ),
        (SPEC_STATUS, {"book": BOOK}, ["spec", "status", BOOK]),
        (SPEC_STATUS, {"book": UNSIGNED}, ["spec", "status", UNSIGNED]),
        (SPEC_STATUS, {"all": "true"}, ["spec", "status", "--all"]),
        (SPEC_SHOW, {"book": BOOK}, ["spec", "show", BOOK]),
        (
            SPEC_SHOW,
            {"book": BOOK, "unit": "ch-staleness"},
            ["spec", "show", BOOK, "--unit", "ch-staleness"],
        ),
        (SPEC_SHOW, {"book": BOOK, "unit": "no-such"}, ["spec", "show", BOOK, "--unit", "no-such"]),
        (UNIT_STATUS, {"book": BOOK}, ["unit", "status", BOOK]),
        (UNIT_STATUS, {"book": UNSIGNED}, ["unit", "status", UNSIGNED]),
    ]


SCHEMAS = {
    STATUS: "draft/dossier/status",
    OUTLINE: "draft/dossier/outline",
    GATE: "draft/gate",
    SYNTHESIS: "review/synthesis",
    SPEC_STATUS: "draft/spec/status",
    SPEC_SHOW: "draft/spec/show",
    UNIT_STATUS: "draft/unit/status",
}


def _ids(cases):
    return [" ".join(argv) for _route, _params, argv in cases]


@pytest.mark.parametrize("route, params, argv", _draft_cases(), ids=_ids(_draft_cases()))
def test_each_draft_route_answers_what_the_cli_prints(client, papers, route, params, argv):
    response = _get(client, route, params)
    _same(response, _cli(papers, "chitragupta.draft", *argv), SCHEMAS[route])


@pytest.mark.parametrize("route, params, argv", _book_cases(), ids=_ids(_book_cases()))
def test_each_book_route_answers_what_the_cli_prints(client, project, route, params, argv):
    response = _get(client, route, params)
    _same(response, _cli(project, "chitragupta.draft", *argv), SCHEMAS[route])


@pytest.mark.parametrize("unit", [None, "section"])
def test_synthesis_answers_what_the_cli_prints_and_files_nothing(client, papers, unit):
    params, argv = {"draft": SURVEY}, ["synthesis", SURVEY]
    if unit:
        params["unit"], argv = unit, [*argv, "--unit", unit]
    response = _get(client, SYNTHESIS, params)
    document = _same(response, _cli(papers, "chitragupta.review", *argv), SCHEMAS[SYNTHESIS])
    assert not document["written"]


def test_the_gate_on_an_assembled_book_answers_what_the_cli_prints(client, papers):
    (papers / BOOK_TEX).parent.mkdir(parents=True)
    shutil.copyfile(papers / TRUST, papers / BOOK_TEX)
    freeze(papers)
    before = tree_state(papers)
    response = _get(client, GATE, {"book": BOOK})
    assert tree_state(papers) == before
    document = _same(response, _cli(papers, "chitragupta.draft", "gate", BOOK_TEX), "draft/gate")
    assert [checked["path"] for checked in document["files"]] == [BOOK_TEX]
    assert document["files"][0]["citations"]


def test_the_steps_view_carries_the_sample_surveys_stages(client, papers):
    document = _get(client, STATUS, {"draft": SURVEY, "steps": "true"}).json()
    assert document["dossiers"][0]["genre"] == "survey"
    assert [stage["id"] for stage in document["dossiers"][0]["stages"]] == [
        "scope",
        "evidence",
        "outline",
        "draft",
        "check",
        "output",
    ]


def test_the_gate_with_no_ledger_answers_what_the_cli_prints(client, project):
    response = _get(client, GATE, {"draft": SURVEY})
    document = _same(response, _cli(project, "chitragupta.draft", "gate", SURVEY), "draft/gate")
    assert document["files"][0]["ok"] is False
    assert document["problem"]


def test_the_steps_with_no_ledger_mark_the_gate_unknown(client, project):
    document = _get(client, STATUS, {"draft": SURVEY, "steps": "true"}).json()
    (entry,) = document["dossiers"]
    assert entry["gate"] is None and entry["gate_problem"]
    check = next(stage for stage in entry["stages"] if stage["id"] == "check")
    assert next(t for t in check["tasks"] if t["id"] == "gate")["state"] == "unknown"


@pytest.mark.parametrize(
    "path, params",
    [
        (OUTLINE, {"draft": "x.md"}),
        (OUTLINE, {"draft": "content/drafts/../x.md"}),
        (OUTLINE, {"draft": SURVEY, "write": "true"}),
        (GATE, {"draft": "/etc/passwd"}),
        (GATE, {"draft": "content/drafts/figures/x.md"}),
        (GATE, {"draft": SURVEY, "formats": "md"}),
        (GATE, {}),
        (GATE, {"draft": SURVEY, "book": BOOK}),
        (GATE, {"book": "content/rendered/twin-basics"}),
        (GATE, {"book": "content/drafts/../../etc"}),
        (GATE, {"book": BOOK, "draft": ""}),
        (SYNTHESIS, {"draft": SURVEY, "write": "true"}),
        (SYNTHESIS, {"draft": SURVEY, "formats": "md"}),
        (SYNTHESIS, {"draft": SURVEY, "unit": "chapter"}),
        (SYNTHESIS, {"draft": "c" * 513}),
        (SPEC_STATUS, {"book": "content/specs/twin-basics", "pipeline": "true"}),
        (SPEC_STATUS, {"book": "content/drafts/../twin-basics"}),
        (SPEC_STATUS, {"book": "content/drafts"}),
        (SPEC_STATUS, {"all": "maybe"}),
        (SPEC_SHOW, {"book": BOOK, "write": "true"}),
        (SPEC_SHOW, {}),
        (UNIT_STATUS, {"book": "content\\drafts\\twin-basics"}),
        (UNIT_STATUS, {"book": ""}),
    ],
)
def test_a_parameter_out_of_bounds_is_422_before_the_core(client, monkeypatch, path, params):
    for module, name in (
        (drafts, "build_dossier_outline"),
        (drafts, "build_gate"),
        (review, "build_synthesis"),
        (book, "build_spec_status"),
        (book, "build_spec_show"),
        (book, "build_unit_status"),
    ):
        monkeypatch.setattr(module, name, lambda *a, **kw: pytest.fail(str(kw)))
    assert _get(client, path, params).status_code == 422


@pytest.mark.parametrize(
    "params", [{}, {"book": BOOK, "all": "true"}, {"all": "true", "pipeline": "true"}]
)
def test_spec_status_needs_exactly_one_of_all_and_a_book(client, project, params):
    response = _get(client, SPEC_STATUS, params)
    assert response.status_code == 400
    assert response.json()["refusal"]["reason"] == "usage"


def test_every_new_route_refuses_a_request_without_the_token(client):
    for path in (OUTLINE, GATE, SYNTHESIS, SPEC_STATUS, SPEC_SHOW, UNIT_STATUS):
        params = {"draft": SURVEY, "book": BOOK}
        assert client.get(path, params=params).status_code == 401


def test_every_new_route_runs_on_the_core_thread(client, monkeypatch):
    seen = []

    def recorded(*args, **kwargs):
        seen.append(threading.current_thread().name)
        return {}

    for module, name in (
        (drafts, "build_dossier_outline"),
        (drafts, "build_gate"),
        (review, "build_synthesis"),
        (book, "build_spec_status"),
        (book, "build_spec_show"),
        (book, "build_unit_status"),
    ):
        monkeypatch.setattr(module, name, recorded)
    assert _get(client, OUTLINE, {"draft": SURVEY}).json() == {}
    assert _get(client, GATE, {"draft": SURVEY}).json() == {}
    assert _get(client, SYNTHESIS, {"draft": SURVEY}).json() == {}
    assert _get(client, SPEC_STATUS, {"all": "true"}).json() == {}
    assert _get(client, SPEC_SHOW, {"book": BOOK}).json() == {}
    assert _get(client, UNIT_STATUS, {"book": BOOK}).json() == {}
    assert seen == ["chitragupta-core_0"] * 6


def _every_input():
    yield from ((route, params) for route, params, _argv in _draft_cases())
    yield from ((route, params) for route, params, _argv in _book_cases())
    yield SYNTHESIS, {"draft": SURVEY}
    yield SYNTHESIS, {"draft": SURVEY, "unit": "document"}


def test_reading_changes_nothing_in_the_project(client, papers, monkeypatch):
    monkeypatch.delenv("CHITRAGUPTA_GATE_CALLER", raising=False)
    for route, params in _every_input():
        _get(client, route, params)
    freeze(papers)
    for route, params in _every_input():
        before = tree_state(papers)
        assert _get(client, route, params).status_code in (200, 404, 409)
        assert tree_state(papers) == before, (route, params)
