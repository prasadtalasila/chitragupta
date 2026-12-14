import os
import shutil
import subprocess
import sys
from pathlib import Path

from chitragupta.core.corpus.ledger_view import build_ledger
from chitragupta.core.draft.paper_passages import paper_passages
from tests.webapp import seed_reader_project
import pytest

from chitragupta.core.refusals import NotFound
from tests.conftest import run_python
from tests.webapp._papers import KEYS, LONG_PASSAGES, OVERVIEW, SOURCES, SYNC, TITLES, seed

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.usefixtures("isolated_config")
def test_it_writes_the_five_sample_papers_one_per_rung(monkeypatch):
    seed(monkeypatch, keys=())
    assert seed_reader_project.main([]) == 0
    for key in KEYS:
        payload = paper_passages(key)
        assert (payload["title"], payload["source"]) == (TITLES[key], SOURCES[key])


@pytest.mark.usefixtures("isolated_config")
def test_it_files_three_papers_in_two_collections_for_the_corpus_filter(monkeypatch):
    seed(monkeypatch, keys=())
    assert seed_reader_project.main([]) == 0
    assert build_ledger(collections=True)["collections"] == [
        {"slug": "twins", "display": "Digital Twins", "papers": 3, "parsed": 3},
        {
            "slug": "twins.operations",
            "display": "Digital Twins / Operations",
            "papers": 2,
            "parsed": 2,
        },
    ]


@pytest.mark.usefixtures("isolated_config")
def test_it_renames_a_collection_for_the_filter_width_check(monkeypatch):
    seed(monkeypatch, keys=())
    assert seed_reader_project.main([]) == 0
    assert seed_reader_project.main(["--collection-name", "twins", "x" * 200]) == 0
    collections = build_ledger(collections=True)["collections"]
    assert collections[0] == {"slug": "twins", "display": "x" * 200, "papers": 3, "parsed": 3}
    assert collections[1]["display"] == "x" * 200 + " / Operations"


@pytest.mark.usefixtures("isolated_config")
def test_it_writes_only_the_keys_it_is_given(monkeypatch):
    seed(monkeypatch, keys=())
    assert seed_reader_project.main([OVERVIEW]) == 0
    assert paper_passages(OVERVIEW)["source"] == "docling"
    with pytest.raises(NotFound):
        paper_passages(SYNC)


def test_it_seeds_the_project_it_is_run_in_as_the_end_to_end_test_runs_it(tmp_path):
    project = tmp_path / "a-project"
    project.mkdir()
    shutil.copyfile(ROOT / "config.toml.example", project / "config.toml")
    env = {**os.environ, "CHITRAGUPTA_PROJECT": str(project), "PYTHONPATH": str(ROOT)}
    done = subprocess.run(
        [sys.executable, "-m", "tests.webapp.seed_reader_project"],
        cwd=ROOT,
        env=env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert (project / "content" / "ledger.sqlite").is_file()
    assert (project / "papers" / "files" / "sample_ml_anomaly_2023.pdf").is_file()


@pytest.mark.usefixtures("isolated_config")
def test_it_writes_the_long_paper_for_the_cost_measure(monkeypatch):
    seed(monkeypatch, keys=())
    assert seed_reader_project.main(["--long", OVERVIEW]) == 0
    payload = paper_passages(OVERVIEW)
    size = sum(len(passage["text"]) for passage in payload["passages"])
    assert (payload["source"], len(payload["passages"])) == ("docling", LONG_PASSAGES)
    assert 3_000_000 <= size <= 3_200_000
    assert payload["passages"][-1]["page"] == LONG_PASSAGES // 40 + 1


def test_its_papers_module_imports_without_pytest_as_the_end_to_end_job_has_none():
    blocked = "import sys; sys.modules['pytest'] = None; import tests.webapp._papers"
    done = run_python("-c", blocked, stdin=subprocess.DEVNULL, timeout=120, check=False)
    assert done.returncode == 0, done.stderr
