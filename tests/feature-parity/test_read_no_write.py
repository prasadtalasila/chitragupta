import importlib.util
import os
import sys
from pathlib import Path

import pytest
from _parity_cases_read import CASES, NETWORK_STATE_CASES, VERBATIM_CASES
from _parity_project import NETWORK_STATES
from _parity_run import BASE, app_for, cli, fresh_clis, request
from fastapi.testclient import TestClient

from chitragupta.core import config
from chitragupta.core.corpus.enrich import embed_index
from chitragupta.core.corpus.enrich.corpus import build_corpus
from chitragupta.core.corpus.passages import write_sidecar
from tests.webapp._tree import freeze, tree_state

CACHES = ("retrieval_index.json", "retrieval_passage_index.json", "overlap", "chroma")
ROUNDS = ("cold", "warm")
CHROMA = importlib.util.find_spec("chromadb") is not None


def _state(root):
    return {
        "content": tree_state(root / "content", exclude=CACHES, parent_of=CACHES),
        "papers": tree_state(root / "papers"),
    }


def _frozen(root):
    freeze(root / "content")
    freeze(root / "papers")
    return _state(root)


def _every_view_twice(root, recorder, tmp_path, cases):
    with TestClient(app_for(tmp_path), base_url=BASE) as client:
        for _ in ROUNDS:
            answers = [request(client, case) for case in cases]
    assert len(recorder.taken()) == len(cases) * len(ROUNDS)
    return answers


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.label)
def test_no_view_changes_a_file_under_the_project_but_the_named_caches(
    case, project, recorder, tmp_path
):
    before = _frozen(project)
    assert not (project / "content" / "chroma").exists()
    (answer,) = _every_view_twice(project, recorder, tmp_path, [case])
    assert _state(project) == before
    assert not (project / "content" / "chroma").exists()
    assert answer.status_code == 200 or "refusal" in answer.json()


@pytest.mark.parametrize("case", NETWORK_STATE_CASES, ids=lambda case: case.setup)
def test_no_state_of_the_network_file_makes_its_view_write(case, project, recorder, tmp_path):
    NETWORK_STATES[case.setup]()
    before = _frozen(project)
    (answer,) = _every_view_twice(project, recorder, tmp_path, [case])
    assert _state(project) == before
    assert answer.status_code == case.status


def test_the_views_answer_with_data_and_not_only_refusals(project, recorder, tmp_path):
    case = next(case for case in CASES if case.status == 200)
    (answer,) = _every_view_twice(project, recorder, tmp_path, [case])
    assert answer.status_code == 200


@pytest.mark.timeout(300)
def test_no_command_the_views_answer_for_changes_a_file_but_the_named_caches(project):
    before = _frozen(project)
    codes = {code for code, _ in fresh_clis(project, CASES)}
    assert _state(project) == before
    assert 0 in codes


STAND_IN = Path(__file__).parent / "stand_in"


@pytest.fixture
def embedded(project, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "sentence_transformers", STAND_IN / "sentence_transformers.py"
    )
    stand_in = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stand_in)
    monkeypatch.setitem(sys.modules, "sentence_transformers", stand_in)
    paths = (str(STAND_IN), os.environ.get("PYTHONPATH"))
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join(filter(None, paths)))
    from chromadb.api.client import SharedSystemClient

    corpus = build_corpus()
    assert embed_index.build_index(corpus)
    for doc in corpus:
        text = (config.PARSED_DIR / f"{doc.citekey}.txt").read_text(encoding="utf-8")
        write_sidecar(doc.citekey, [{"text": text, "label": "text", "page": 1}])
    SharedSystemClient.clear_system_cache()
    return project


def _verbatim_views_and_commands(embedded, recorder, tmp_path):
    answers = _every_view_twice(embedded, recorder, tmp_path, VERBATIM_CASES)
    for case in VERBATIM_CASES:
        cli(case)
    scans = [answer.json() for answer in answers if "tiers_not_run" in answer.json()]
    assert scans
    assert [scan["tiers_not_run"] for scan in scans] == [[]] * len(scans)


@pytest.mark.skipif(not CHROMA, reason="the enrich extra is not installed")
def test_the_verbatim_views_change_nothing_but_the_named_caches_against_an_embedding_index(
    embedded, recorder, tmp_path
):
    before = _frozen(embedded)
    _verbatim_views_and_commands(embedded, recorder, tmp_path)
    assert _state(embedded) == before
