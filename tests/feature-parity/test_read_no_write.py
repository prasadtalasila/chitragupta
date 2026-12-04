import importlib.util
import sys
import types

import numpy
import pytest
from _parity_cases_read import CASES, VERBATIM_CASES
from _parity_run import BASE, app_for, cli, fresh_clis, request
from fastapi.testclient import TestClient

from chitragupta.core.corpus.enrich import embed_index
from chitragupta.core.corpus.enrich.corpus import build_corpus
from tests.webapp._tree import freeze, tree_state

CACHES = ("retrieval_index.json", "retrieval_passage_index.json", "overlap")
ROUNDS = ("cold", "warm")
CHROMA = importlib.util.find_spec("chromadb") is not None


def _state(root, *, besides=()):
    skipped = (*CACHES, *besides)
    return {
        "content": tree_state(root / "content", exclude=skipped, parent_mtime_of=skipped),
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


def test_no_view_changes_a_file_under_the_project_but_the_named_caches(project, recorder, tmp_path):
    before = _frozen(project)
    assert not (project / "content" / "chroma").exists()
    answers = _every_view_twice(project, recorder, tmp_path, CASES)
    assert _state(project) == before
    assert 200 in {answer.status_code for answer in answers}


def test_no_command_the_views_answer_for_changes_a_file_but_the_named_caches(project):
    before = _frozen(project)
    codes = {code for code, _ in fresh_clis(project, CASES)}
    assert _state(project) == before
    assert 0 in codes


class _Model:
    def __init__(self, name):
        self.name = name

    def encode(self, texts, **_options):
        return numpy.array([[float(len(text)), float(sum(map(ord, text[:8])))] for text in texts])


@pytest.fixture
def embedded(project, monkeypatch):
    stand_in = types.ModuleType("sentence_transformers")
    stand_in.SentenceTransformer = _Model
    monkeypatch.setitem(sys.modules, "sentence_transformers", stand_in)
    from chromadb.api.client import SharedSystemClient

    assert embed_index.build_index(build_corpus())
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
def test_the_verbatim_views_change_nothing_but_the_index_against_an_embedding_index(
    embedded, recorder, tmp_path
):
    freeze(embedded / "content")
    freeze(embedded / "papers")
    before = _state(embedded, besides=("chroma",))
    _verbatim_views_and_commands(embedded, recorder, tmp_path)
    assert _state(embedded, besides=("chroma",)) == before


@pytest.mark.skipif(not CHROMA, reason="the enrich extra is not installed")
@pytest.mark.xfail(
    strict=True,
    reason="chromadb rewrites chroma.sqlite3 and the segment files whenever a process opens "
    "the index, a read included; the CLI does the same (owner question, #1269 S4)",
)
def test_the_verbatim_views_leave_the_embedding_index_as_it_was(embedded, recorder, tmp_path):
    before = _frozen(embedded)
    _verbatim_views_and_commands(embedded, recorder, tmp_path)
    assert _state(embedded) == before
