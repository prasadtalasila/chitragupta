import json
import os
import shutil
import subprocess
import threading

import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.webapp import corpus, drafts, paper
from tests.conftest import REPO_ROOT, run_python
from tests.document_schemas import mismatch
from tests.webapp._papers import ANOMALY, FACTORY, INTEROP, OVERVIEW, SYNC, write
from tests.webapp._tree import freeze, tree_state
from tests.webapp.conftest import AUTH

CLI_TIMEOUT = 120
LEDGER = "/api/corpus/ledger"
STATUS = "/api/draft/dossier/status"
TLDR = "/api/draft/tldr/show"
FIGURES = "/api/draft/figures"

LEDGER_INPUTS = [
    ({"find": "twin"}, ["--find", "twin"]),
    ({"find": "sample_dt", "in": "citekey"}, ["--find", "sample_dt", "--in", "citekey"]),
    ({"find": "gupta", "in": "author"}, ["--find", "gupta", "--in", "author"]),
    ({"find": "standards", "in": "title"}, ["--find", "standards", "--in", "title"]),
    ({"find": "twin", "status": "parsed"}, ["--find", "twin", "--status", "parsed"]),
    ({"author": "C. Chen"}, ["--author", "C. Chen"]),
    *[
        ({"sort": sort}, ["--sort", sort])
        for sort in ("citekey", "title", "authors", "year", "status")
    ],
    *[
        ({"sort": sort, "desc": "true"}, ["--sort", sort, "--desc"])
        for sort in ("match", "title", "authors", "year", "status")
    ],
    ({"find": "sample", "grouped": "true"}, ["--find", "sample", "--grouped"]),
    ({"find": "d", "grouped": "true", "limit": "2"}, ["--find", "d", "--grouped", "--limit", "2"]),
]

EXIT = {200: 0, 400: 2, 404: 1, 409: 1, 503: 3}


@pytest.fixture
def project(isolated_config, monkeypatch, tmp_path):
    shutil.copyfile(REPO_ROOT / "config.toml", tmp_path / "config.toml")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path.resolve())
    return tmp_path


@pytest.fixture
def papers(project):
    write()
    return project


def _cli(root, *argv):
    env = {**os.environ, "CHITRAGUPTA_PROJECT": str(root), "BIB_FILE": str(config.BIB_FILE_PATH)}
    done = run_python(
        "-m", *argv, "--json", cwd=root, env=env, stdin=subprocess.DEVNULL, timeout=CLI_TIMEOUT
    )
    return done.returncode, json.loads(done.stdout)


def _get(client, path, params):
    return client.get(path, params=params, headers=AUTH)


def _same(response, cli, schema):
    code, document = cli
    assert response.json() == document
    assert code == EXIT[response.status_code]
    name = schema if response.status_code == 200 else "refusal"
    assert mismatch(response.json(), name) is None
    return document


@pytest.mark.parametrize(
    "params, argv", LEDGER_INPUTS, ids=[" ".join(a) for _p, a in LEDGER_INPUTS]
)
def test_the_ledgers_search_answers_what_the_cli_prints(client, papers, params, argv):
    response = _get(client, LEDGER, params)
    _same(response, _cli(papers, "chitragupta.corpus", "ledger", *argv), "corpus/ledger")


def test_each_field_finds_its_own_rows(client, papers):
    def keys(params):
        return [row["citekey"] for row in _get(client, LEDGER, params).json()["rows"]]

    assert keys({"find": "synchronisation"}) == [SYNC]
    assert keys({"find": "chen", "in": "author"}) == [SYNC]
    assert keys({"find": "interop", "in": "citekey"}) == [INTEROP]
    assert keys({"find": "anomaly", "in": "title"}) == [ANOMALY]
    assert keys({"sort": "year"}) == [INTEROP, FACTORY, SYNC, ANOMALY, OVERVIEW]
    found = _get(client, LEDGER, {"find": "e", "grouped": "true", "limit": "1"}).json()
    assert found["counts"]["authors"] > len(found["authors"]) == 1


def _draft(name, text):
    path = config.DRAFTS_DIR / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    dossier.init(path, "survey")
    return path


def test_dossier_status_with_no_dossiers_answers_what_the_cli_prints(client, papers):
    response = _get(client, STATUS, {"all": "true"})
    document = _same(
        response,
        _cli(papers, "chitragupta.draft", "dossier", "status", "--all"),
        "draft/dossier/status",
    )
    assert document["dossiers"] == []
    assert "view" not in document


def test_dossier_status_reports_a_clean_dossier_and_a_missing_citekey(client, project):
    write((OVERVIEW, FACTORY))
    _draft("clean.md", f"# Clean\n\n## 1. One\n\nAs [@{OVERVIEW}] says.\n")
    gap = _draft("gap.md", f"# Gap\n\n## 1. One\n\nAs [@{SYNC}] says.\n")
    evidence = dossier.dossier_dir(gap) / dossier.EVIDENCE_MD
    evidence.write_text(f"# Evidence\n\n## `{SYNC}`\n\n- quote: x\n", encoding="utf-8")
    response = _get(client, STATUS, {"all": "true"})
    document = _same(
        response,
        _cli(project, "chitragupta.draft", "dossier", "status", "--all"),
        "draft/dossier/status",
    )
    clean, gap = document["dossiers"]
    assert (clean["clean"], clean["corpus_available"]) == (True, True)
    assert gap["clean"] is False
    assert SYNC in json.dumps(gap["missing"])


def test_dossier_status_of_one_draft_answers_what_the_cli_prints(client, papers):
    draft = str(_draft("clean.md", f"# Clean\n\n## 1. One\n\nAs [@{OVERVIEW}] says.\n"))
    response = _get(client, STATUS, {"draft": draft})
    _same(
        response,
        _cli(papers, "chitragupta.draft", "dossier", "status", draft),
        "draft/dossier/status",
    )


@pytest.mark.parametrize("params", [{}, {"all": "true", "draft": "content/drafts/clean.md"}])
def test_dossier_status_needs_exactly_one_of_all_and_a_draft(client, papers, params):
    response = _get(client, STATUS, params)
    assert response.status_code == 400
    assert response.json()["refusal"]["reason"] == "usage"


def test_tldr_show_answers_what_the_cli_prints(client, papers):
    for key in (OVERVIEW, FACTORY):
        response = _get(client, TLDR, {"citekey": key})
        document = _same(
            response, _cli(papers, "chitragupta.draft", "tldr", "show", key), "draft/tldr/show"
        )
        assert "requested" not in document


def test_tldr_show_reports_a_recorded_summary(client, papers):
    from chitragupta.core.corpus import ledger
    from chitragupta.core.draft import tldr

    with ledger.reading() as con:
        tldr.write(con, SYNC, "Push state on every change.")
    response = _get(client, TLDR, {"citekey": SYNC})
    document = _same(
        response, _cli(papers, "chitragupta.draft", "tldr", "show", SYNC), "draft/tldr/show"
    )
    assert (document["source"], document["summary"]) == ("human", "Push state on every change.")


def test_figures_with_no_index_say_why(client, papers):
    response = _get(client, FIGURES, {"citekey": OVERVIEW})
    document = _same(
        response, _cli(papers, "chitragupta.draft", "figures", OVERVIEW), "draft/figures"
    )
    assert document["figures"] is None
    assert OVERVIEW in document["reason"]


def test_a_key_the_ledger_lacks_is_404_for_figures_and_unknown_for_tldr(client, project):
    write((OVERVIEW,))
    response = _get(client, FIGURES, {"citekey": SYNC})
    _same(response, _cli(project, "chitragupta.draft", "figures", SYNC), "draft/figures")
    assert response.status_code == 404
    response = _get(client, TLDR, {"citekey": SYNC})
    document = _same(
        response, _cli(project, "chitragupta.draft", "tldr", "show", SYNC), "draft/tldr/show"
    )
    assert document["source"] == "unknown"


@pytest.mark.parametrize(
    "path, params",
    [
        (LEDGER, {"in": "abstract"}),
        (LEDGER, {"sort": "pages"}),
        (LEDGER, {"limit": "0"}),
        (LEDGER, {"limit": "51"}),
        (LEDGER, {"find": ""}),
        (LEDGER, {"find": "f" * (corpus.MAX_TEXT + 1)}),
        (LEDGER, {"author": "a" * (corpus.MAX_TEXT + 1)}),
        (LEDGER, {"desc": "maybe"}),
        (STATUS, {"all": "maybe"}),
        (STATUS, {"draft": "d" * (corpus.MAX_TEXT + 1)}),
        (TLDR, {}),
        (TLDR, {"citekey": "k" * (paper.MAX_CITEKEY + 1)}),
        (FIGURES, {"citekey": ""}),
    ],
)
def test_a_parameter_out_of_bounds_is_422_before_the_core(client, monkeypatch, path, params):
    for module, name in (
        (corpus, "build_ledger"),
        (drafts, "build_dossier_status"),
        (paper, "build_tldr_show"),
        (paper, "build_figures"),
    ):
        monkeypatch.setattr(module, name, lambda *a, **kw: pytest.fail(str(kw)))
    assert _get(client, path, params).status_code == 422


def test_every_new_route_refuses_a_request_without_the_token(client):
    for path in (STATUS, TLDR, FIGURES):
        assert client.get(path, params={"citekey": OVERVIEW, "all": "true"}).status_code == 401


def test_every_new_route_runs_on_the_core_thread(client, monkeypatch):
    seen = []

    def recorded(*args, **kwargs):
        seen.append(threading.current_thread().name)
        return {}

    monkeypatch.setattr(drafts, "build_dossier_status", recorded)
    monkeypatch.setattr(paper, "build_tldr_show", recorded)
    monkeypatch.setattr(paper, "build_figures", recorded)
    assert _get(client, STATUS, {"all": "true"}).json() == {}
    assert _get(client, TLDR, {"citekey": OVERVIEW}).json() == {}
    assert _get(client, FIGURES, {"citekey": OVERVIEW}).json() == {}
    assert seen == ["chitragupta-core_0"] * 3


def test_reading_changes_nothing_in_the_project(client, papers):
    draft = str(_draft("clean.md", f"# Clean\n\n## 1. One\n\nAs [@{OVERVIEW}] says.\n"))
    _get(client, STATUS, {"all": "true"})
    freeze(papers)
    before = tree_state(papers)
    for params, _argv in LEDGER_INPUTS:
        assert _get(client, LEDGER, params).status_code == 200
    assert _get(client, STATUS, {"all": "true"}).status_code == 200
    assert _get(client, STATUS, {"draft": draft}).status_code == 200
    for key in (OVERVIEW, SYNC, FACTORY):
        assert _get(client, TLDR, {"citekey": key}).status_code == 200
        assert _get(client, FIGURES, {"citekey": key}).status_code == 200
    assert tree_state(papers) == before
