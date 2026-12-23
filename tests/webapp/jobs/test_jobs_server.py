import asyncio
import json
import os
import shutil
import signal
import sys
import threading
import time

import httpx
import pytest

from chitragupta.core import runlock
from chitragupta.core.policy import scope
from chitragupta.webapp import _jobs, _server
from chitragupta.webapp._app import build_app
from tests.conftest import run_python
from tests.document_schemas import mismatch
from tests.webapp.conftest import idle_sessions, make_app_dir
from tests.webapp.jobs import kit
from tests.webapp.jobs.kit import drained, kinds
from tests.webapp.test_webapp_server import _first_line, _shell_claude, _start_webapp, _stop_group

TOKEN = "t" * 43
KEYS = ("sample_dt_overview_2024", "sample_dt_sync_2023")
SAMPLE = kit.REPO_ROOT / "docs" / "examples" / "sample-project"
SAMPLE_FILES = SAMPLE / "papers" / "files"
DRAFT = "content/drafts/dt-overview/survey.md"
READ_PDF = "#!/bin/sh\nprintf 'Page one of the stand-in.\\fPage two.\\n'\n"
SLOW_PDF = '#!/bin/sh\nmkdir -p "{pids}"\n: > "{pids}/$$"\nexec sleep 30\n'


def _papers(root, pdftotext):
    papers = root / "papers"
    papers.mkdir(parents=True, exist_ok=True)
    entries = []
    for key in KEYS:
        shutil.copy(SAMPLE_FILES / f"{key}.pdf", papers / f"{key}.pdf")
        entries.append(
            f"@article{{{key},\n  title = {{T}},\n  file = {{{key}.pdf:{key}.pdf:application/pdf}},\n}}\n"
        )
    (papers / "bibliography.bib").write_text("\n".join(entries), encoding="utf-8")
    bin_dir = root / "pdfbin"
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / "pdftotext").write_text(pdftotext, encoding="utf-8")
    (bin_dir / "pdftotext").chmod(0o755)
    return bin_dir


def _lock(root):
    return root / "content" / "pipeline.lock.db"


async def _real(argv, after=0):
    runner = _jobs.JobRunner()
    job = await runner.start("corpus sync", argv)
    return job, await drained(runner.attach(job, after))


@pytest.mark.skipif(sys.platform == "win32", reason="a shell-script pdftotext stand-in")
def test_a_real_sync_relays_the_clis_own_lines_to_its_result(project, monkeypatch):
    bin_dir = _papers(project, READ_PDF)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    job, found = kit.run(_real(_jobs.command_for("corpus sync", [])))
    relayed = [each["data"] for each in found if each["id"] is not None]
    assert [mismatch(line, "corpus sync") for line in relayed] == [None] * len(relayed)
    parsed = sorted(line["citekey"] for line in relayed if line["kind"] == "parsed")
    assert parsed == sorted(KEYS)
    assert (job.outcome, job.exit_code) == ("result", 0)
    assert job.command == "python -m chitragupta.corpus sync --json"
    assert (project / "content" / "ledger.sqlite").exists()


def test_a_terminal_writer_holding_the_lock_refuses_the_job_with_exit_2(project):
    _lock(project).parent.mkdir(parents=True)
    with runlock.pipeline_lock(_lock(project)):
        job, found = kit.run(_real(_jobs.command_for("corpus sync", [])))
    assert (job.outcome, job.exit_code) == ("refusal", 2)
    assert found[-2]["data"]["refusal"]["reason"] == "writer_busy"
    assert mismatch(found[-2]["data"], "corpus sync") is None
    assert not (project / "content" / "ledger.sqlite").exists()


def test_a_job_holding_the_lock_refuses_a_terminal_sync_with_exit_2(project, tmp_path):
    gate = tmp_path / "go"
    notice = {"kind": "notice", "channel": "report", "text": "holding"}

    async def go():
        runner = _jobs.JobRunner()
        job = await runner.start(
            "corpus sync", kit.argv(tmp_path, [{"emit": notice}, {"wait": str(gate)}])
        )
        reader = runner.attach(job, 0)
        await kit.until(reader, lambda e: e["event"] == "notice")
        env = {**os.environ, "CHITRAGUPTA_PROJECT": str(project)}
        terminal = await asyncio.to_thread(
            run_python, "-m", "chitragupta.corpus", "sync", "--json", cwd=project, env=env
        )
        gate.touch()
        await drained(reader)
        return job, terminal

    job, terminal = kit.run(go())
    assert terminal.returncode == 2
    assert json.loads(terminal.stdout.splitlines()[-1])["refusal"]["reason"] == "writer_busy"
    assert job.outcome == "result"


def test_with_the_scope_variable_planted_the_guard_refuses_the_job(project, tmp_path, monkeypatch):
    planted = tmp_path / "scope"
    planted.write_text("read\n", encoding="utf-8")
    monkeypatch.setenv(scope.VARIABLE, str(planted))
    job, found = kit.run(_real(_jobs.command_for("corpus sync", ["--remove-stale"])))
    assert job.outcome == "refusal" and job.exit_code != 0
    assert found[-2]["data"]["refusal"]["reason"] == "write_scope"
    assert not _lock(project).exists()


def _serving(app, sock):
    server = _server.make_server(app, on_stopping=[app.app.state.jobs.stop_all])
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.02)
    assert server.started
    return server, thread


def _stream_then_stop(server, port):
    headers = {"Authorization": f"Bearer {TOKEN}", "Origin": f"http://127.0.0.1:{port}"}
    base = f"http://127.0.0.1:{port}"
    seen = []
    with httpx.Client(base_url=base, headers=headers, timeout=30) as client:
        job = client.post("/api/corpus/sync", json={}).json()["job"]
        with client.stream("GET", f"/api/jobs/{job['id']}/events") as stream:
            for line in stream.iter_lines():
                seen.append(line)
                if line == "event: notice":
                    started = time.monotonic()
                    server.should_exit = True
    return seen, started


def test_stopping_the_real_server_stops_the_job_and_every_worker(project, tmp_path, monkeypatch):
    pids = tmp_path / "pids"
    steps = [{"pool": {"workers": 2, "pids": str(pids)}}, {"sleep": 60}]
    monkeypatch.setattr(_jobs, "command_for", lambda verb, options: kit.argv(tmp_path, steps))
    sock = _server.bind_socket(0)
    port = sock.getsockname()[1]
    app = build_app(
        port=port,
        token=TOKEN,
        static_dir=make_app_dir(tmp_path / "app"),
        sessions=idle_sessions(tmp_path),
    )
    server, thread = _serving(app, sock)
    try:
        seen, started = _stream_then_stop(server, port)
        thread.join(timeout=_server.STOPPING_BOUND + 10)
        elapsed = time.monotonic() - started
    finally:
        server.should_exit = True
        sock.close()
    assert not thread.is_alive() and elapsed < _server.STOPPING_BOUND
    assert seen[-2] == 'data: {"kind":"closed","why":"server_stopping"}'
    ended = app.app.state.jobs.current
    assert (ended.outcome, ended.exit_code) == ("interrupted", 130)
    assert not any(kit.alive(pid) for pid in kit.pids(pids))
    with runlock.pipeline_lock(_lock(project)):
        pass


@pytest.mark.skipif(sys.platform == "win32", reason="SIGINT cannot be sent to a child on Windows")
def test_sigint_to_the_webapp_stops_a_real_sync_and_leaves_no_process(tmp_path, app_dir):
    pids = tmp_path / "pdftotext-pids"
    bin_dir = _shell_claude(tmp_path)
    slow = _papers(tmp_path, SLOW_PDF.format(pids=pids))
    shutil.copy(slow / "pdftotext", bin_dir / "pdftotext")
    child = _start_webapp(tmp_path, app_dir, bin_dir, PARSER_WORKERS="2")
    try:
        url = _first_line(child).strip()
        seen, elapsed = kit.run(_sync_then_sigint(child, url, pids))
        assert child.wait(timeout=_server.STOPPING_BOUND + 10) == 0
    finally:
        _stop_group(child)
    assert "parsing" in kinds(seen) and seen[-1]["data"]["why"] == "server_stopping"
    assert elapsed < _server.STOPPING_BOUND
    assert len(kit.pids(pids)) == 2
    assert not any(kit.alive(pid) for pid in kit.pids(pids))
    with runlock.pipeline_lock(_lock(tmp_path)):
        pass


async def _sync_then_sigint(child, url, pids):
    port = int(url.split("127.0.0.1:", 1)[1].split("/", 1)[0])
    token = url.split("#token=", 1)[1]
    headers = {"Authorization": f"Bearer {token}", "Origin": f"http://127.0.0.1:{port}"}
    async with httpx.AsyncClient(
        base_url=f"http://127.0.0.1:{port}", headers=headers, timeout=30
    ) as client:
        job = (await client.post("/api/corpus/sync", json={})).json()["job"]
        seen = []
        async with client.stream("GET", f"/api/jobs/{job['id']}/events") as stream:
            async for line in stream.aiter_lines():
                if line.startswith("data: "):
                    seen.append(
                        {"event": json.loads(line[6:])["kind"], "data": json.loads(line[6:])}
                    )
                if seen and seen[-1]["event"] == "parsing" and not hasattr(child, "stopped_at"):
                    while not pids.exists() or len(kit.pids(pids)) < 2:
                        await asyncio.sleep(0.05)
                    child.stopped_at = time.monotonic()
                    child.send_signal(signal.SIGINT)
    return seen, time.monotonic() - child.stopped_at


def _refused(found):
    return found[-2]["data"]["refusal"]


def test_an_enrich_with_no_ledger_ends_in_the_clis_refusal(project):
    job, found = kit.run(_real(_jobs.command_for("enrich", ["--stages=seed-topics"])))
    assert (job.outcome, job.exit_code) == ("refusal", 1)
    assert _refused(found)["reason"] == "no_ledger"
    assert mismatch(found[-2]["data"], "enrich") is None


def test_an_enrich_scoped_to_a_draft_with_a_whole_corpus_stage_is_refused_with_3(
    tmp_path, monkeypatch
):
    sample = tmp_path / "sample"
    shutil.copytree(SAMPLE, sample)
    monkeypatch.chdir(sample)
    monkeypatch.setattr(_jobs.config, "PROJECT_ROOT", sample)
    options = ["--stages=embed", f"--for-draft={DRAFT}"]
    job, found = kit.run(_real(_jobs.command_for("enrich", options)))
    assert (job.outcome, job.exit_code) == ("refusal", 3)
    assert mismatch(found[-2]["data"], "enrich") is None
    assert not (sample / "content" / "pipeline.lock.db").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="a shell-script pdftotext stand-in")
def test_a_real_enrich_after_a_real_sync_relays_its_stage_lines(project, monkeypatch):
    bin_dir = _papers(project, READ_PDF)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    synced, _ = kit.run(_real(_jobs.command_for("corpus sync", [])))
    job, found = kit.run(
        _real(_jobs.command_for("enrich", ["--target=host", "--stages=seed-topics"]))
    )
    relayed = [each["data"] for each in found if each["id"] is not None]
    assert synced.outcome == "result"
    assert [mismatch(line, "enrich") for line in relayed] == [None] * len(relayed)
    assert [line["kind"] for line in relayed][:2] == ["start", "notice"]
    assert "stage" in [line["kind"] for line in relayed] and job.outcome == "result"
    assert job.command == "python -m chitragupta.enrich --stages seed-topics --json"
