import asyncio
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

import chitragupta
from chitragupta.core import runlock
from chitragupta.core.refusals import Conflict, NotFound
from chitragupta.webapp import _jobs, _jobs_buffer, _jobs_job, _jobs_process
from chitragupta.webapp._jobs import Job, JobRunner
from tests.document_schemas import mismatch
from tests.webapp.agent.agent_app import loop_idle
from tests.webapp.jobs import kit
from tests.webapp.jobs.kit import argv, drained, kinds, run, until

NOTICE = {"kind": "notice", "channel": "report", "text": "one"}
PROGRESS = {"kind": "progress", "done": 1, "total": 2, "citekey": "sample_dt_sync_2023"}
FAST = (0.5, 0.5)


def _lock(root):
    return root / "content" / "pipeline.lock.db"


def _job(**process):
    return Job("corpus sync", SimpleNamespace(pid=7, returncode=None, **process))


async def _whole(runner, steps, directory, after=0):
    job = await runner.start("corpus sync", argv(directory, steps))
    return job, await drained(runner.attach(job, after))


def test_a_job_relays_each_line_as_written_numbered_from_one(project, tmp_path):
    steps = [{"emit": NOTICE}, {"raw": "not json\n"}, {"emit": PROGRESS}, {"raw": "\n"}]
    job, found = run(_whole(JobRunner(), steps, tmp_path))
    assert kinds(found) == ["job", "start", "notice", "output", "progress", "result", "job"]
    assert found[0]["data"]["job"]["state"] == "running"
    relayed = found[1:-1]
    assert [each["id"] for each in relayed] == [1, 2, 3, 4, 5]
    assert relayed[1]["data"] == NOTICE | {"kind": "notice"}
    assert relayed[2]["data"] == {"kind": "output", "text": "not json"}
    end = found[-1]["data"]["job"]
    assert (end["state"], end["outcome"], end["exit_code"], end["last_id"]) == (
        "ended",
        "result",
        0,
        5,
    )
    assert end["command"] == relayed[0]["data"]["command"]
    assert end["stderr_tail"] is None and end["ended_at"] and job.snapshot() == end
    for event in found:
        assert mismatch(event["data"], "webapp job-event") is None or event["id"] is not None


def test_each_relayed_line_is_the_childs_bytes_not_a_reserialisation():
    job = _job()
    text = '{"kind":  "notice", "channel": "report", "text": "caf\\u00e9"}'
    job.take(text.encode() + b"\r\n")
    assert job.buffer.after(0)[1][0].text == text


@pytest.mark.parametrize(
    "line",
    ['{"kind": "job", "job": {}}', "[1, 2]", '{"kind": 3}', '{"kind": "notice",\r"text": "x"}'],
)
def test_a_line_that_is_not_a_commands_event_is_relayed_as_output(line):
    job = _job()
    job.take(line.encode())
    (held,) = job.buffer.after(0)[1]
    assert (held.kind, json.loads(held.text)) == ("output", {"kind": "output", "text": line})


def test_a_reader_cut_off_as_slow_stops_receiving(monkeypatch):
    monkeypatch.setattr(_jobs_buffer, "SLOW", 1)
    job = _job()
    reader = run(_attached(job))
    for _ in range(3):
        job.take(json.dumps(NOTICE).encode())
    assert reader.cut and reader not in job.readers


async def _attached(job):
    return job.attach(job.last_id)


def test_output_is_cut_to_its_limit():
    job = _job()
    job.take(b"x" * (_jobs_job.OUTPUT_CHARS + 50))
    (held,) = job.buffer.after(0)[1]
    assert len(json.loads(held.text)["text"]) == _jobs_job.OUTPUT_CHARS


def test_a_mebibyte_line_arrives_whole(project, tmp_path):
    big = {**NOTICE, "text": "x" * (1024 * 1024)}
    _job_, found = run(_whole(JobRunner(), [{"emit": big}], tmp_path))
    assert found[2]["data"]["text"] == big["text"]


def test_a_line_over_the_limit_is_named_and_the_relay_goes_on(project, tmp_path, monkeypatch):
    monkeypatch.setattr(_jobs, "LINE_LIMIT", 1024)
    steps = [{"raw": "y" * 4096 + "\n"}, {"emit": NOTICE}]
    _job_, found = run(_whole(JobRunner(), steps, tmp_path))
    texts = [each["data"].get("text") for each in found if each["event"] == "output"]
    assert "a line longer than the relay's limit was dropped" in texts
    assert "notice" in kinds(found) and found[-1]["data"]["job"]["outcome"] == "result"


def test_the_child_runs_this_package_in_the_servers_project_and_directory(project, tmp_path):
    _job_, found = run(_whole(JobRunner(), [{"facts": None}], tmp_path))
    facts = json.loads(next(e for e in found if e["event"] == "notice")["data"]["text"])
    assert Path(facts["file"]) == Path(chitragupta.__file__).resolve()
    assert facts["safe_path"] is True
    assert Path(facts["root"]) == project and Path(facts["cwd"]) == project


def test_the_environment_puts_the_servers_package_first_and_names_the_project(project, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", "elsewhere")
    found = _jobs.environment()
    package = str(Path(chitragupta.__file__).resolve().parent.parent)
    assert found["PYTHONPATH"] == os.pathsep.join([package, "elsewhere"])
    assert found["CHITRAGUPTA_PROJECT"] == str(project)
    monkeypatch.delenv("PYTHONPATH")
    assert _jobs.environment()["PYTHONPATH"] == package


@pytest.mark.parametrize("name", ["CLAUDE_CODE_SESSION_ID", "CODEX_THREAD_ID", "OPENCODE"])
def test_a_job_does_not_inherit_an_agents_session(project, monkeypatch, name):
    monkeypatch.setenv(name, "1")
    assert name not in _jobs.environment()


@pytest.mark.parametrize(
    "verb, options, tail",
    [
        ("corpus sync", ["--reparse"], ["chitragupta.corpus", "sync", "--json", "--reparse"]),
        ("enrich", [], ["chitragupta.enrich", "--json"]),
    ],
)
def test_the_command_is_this_interpreter_with_the_working_directory_off_the_path(
    verb, options, tail
):
    assert _jobs.command_for(verb, options) == [sys.executable, "-P", "-m", *tail]


def test_a_second_start_while_one_runs_is_refused_and_spawns_nothing(project, tmp_path):
    gate = tmp_path / "go"

    async def go():
        runner = JobRunner()
        first = await runner.start("corpus sync", argv(tmp_path, [{"wait": str(gate)}]))
        with pytest.raises(Conflict, match="already running"):
            await runner.start("enrich", argv(tmp_path, []))
        assert runner.current is first
        gate.touch()
        await drained(runner.attach(first, 0))
        second = await runner.start("enrich", argv(tmp_path, []))
        await drained(runner.attach(second, 0))
        return first, second

    first, second = run(go())
    assert first.id != second.id and second.outcome == "result"


def test_two_starts_at_once_spawn_one_job(project, tmp_path):
    async def go():
        runner = JobRunner()
        both = await asyncio.gather(
            runner.start("corpus sync", argv(tmp_path, [])),
            runner.start("corpus sync", argv(tmp_path, [])),
            return_exceptions=True,
        )
        started = [each for each in both if isinstance(each, Job)]
        await drained(runner.attach(started[0], 0))
        return both

    both = run(go())
    assert sum(isinstance(each, Conflict) for each in both) == 1


def test_a_job_is_found_by_its_id_only(project, tmp_path):
    async def go():
        runner = JobRunner()
        with pytest.raises(NotFound):
            runner.job("0" * 16)
        job, _ = await _whole(runner, [], tmp_path)
        assert runner.job(job.id) is job
        with pytest.raises(NotFound):
            runner.job("f" * 16)

    run(go())


def test_a_reader_attaching_late_or_part_way_gets_what_it_missed(project, tmp_path):
    gate = tmp_path / "go"
    steps = [{"emit": NOTICE}, {"emit": PROGRESS}, {"wait": str(gate)}, {"emit": NOTICE}]

    async def go():
        runner = JobRunner()
        job = await runner.start("corpus sync", argv(tmp_path, steps))
        early = runner.attach(job, 0)
        await until(early, lambda e: e["event"] == "progress")
        late, middle = runner.attach(job, 0), runner.attach(job, 2)
        gate.touch()
        return [await drained(reader) for reader in (early, late, middle)], runner.attach(job, 3)

    (early, late, middle), ended = run(go())
    assert kinds(late) == ["job", "start", "notice", "progress", "notice", "result", "job"]
    assert kinds(middle) == ["job", "progress", "notice", "result", "job"]
    assert [e["id"] for e in middle if e["id"]] == [3, 4, 5]
    replay = run(drained(ended))
    assert kinds(replay) == ["job", "notice", "result", "job"]
    assert replay[0]["data"]["job"]["state"] == "ended"


def test_a_reader_behind_what_is_held_is_told_how_many_it_missed():
    job = _job()
    job.buffer = _jobs_buffer.Buffer(lines=1)
    for text in ("a", "b", "c"):
        job.take(json.dumps({**NOTICE, "text": text}).encode())
    found = run(_first(job.attach(0), 3))
    assert kinds(found) == ["job", "gap", "notice"]
    assert found[1]["data"] == {"kind": "gap", "missed": 2}


async def _first(reader, count):
    return [kit.parse(await reader.get()) for _ in range(count)]


def test_a_reader_that_leaves_leaves_the_job_running(project, tmp_path):
    gate = tmp_path / "go"

    async def go():
        runner = JobRunner()
        job = await runner.start("corpus sync", argv(tmp_path, [{"wait": str(gate)}]))
        reader = runner.attach(job, 0)
        job.readers.discard(reader)
        await loop_idle()
        state = job.state
        gate.touch()
        await job.ended.wait()
        return state, job

    state, job = run(go())
    assert state == "running" and job.outcome == "result"


@pytest.mark.parametrize(
    "steps, outcome, code",
    [
        ([{"raise": "boom"}], "error", 1),
        ([{"stderr": "last words\n"}, {"exit": 5}], "stopped", 5),
        ([{"interrupt": None}], "interrupted", 130),
    ],
)
def test_the_outcome_and_exit_code_come_from_the_child(project, tmp_path, steps, outcome, code):
    job, _found = run(_whole(JobRunner(), steps, tmp_path))
    assert (job.outcome, job.exit_code) == (outcome, code)
    if outcome == "error":
        assert "RuntimeError: boom" in job.stderr_tail
    if outcome == "stopped":
        assert job.stderr_tail == "last words"
    if outcome == "interrupted":
        assert job.stderr_tail is None


def test_the_stderr_tail_keeps_the_last_lines():
    job = _job()
    job.stderr = bytearray("".join(f"line {n}\n" for n in range(150)).encode())
    job.finish(1)
    assert job.stderr_tail.splitlines() == [f"line {n}" for n in range(50, 150)]


def test_a_held_writer_lock_ends_the_job_with_the_clis_refusal(project, tmp_path):
    with runlock.pipeline_lock(_lock(project)):
        job, found = run(_whole(JobRunner(), [], tmp_path))
    refusal = found[-2]["data"]
    assert (job.outcome, job.exit_code) == ("refusal", 2)
    assert refusal["refusal"]["reason"] == "writer_busy"


class _Slow(_jobs_process.PosixGroup):
    def __init__(self, real, skipped):
        super().__init__()
        self.real, self.skipped, self.steps, self.adopted = real, skipped, [], []

    def interrupt(self, pid):
        self._step("interrupt", pid)

    def terminate(self, pid):
        self._step("terminate", pid)

    def kill(self, pid):
        self._step("kill", pid)

    def reap(self, pid):
        self._step("reap", pid)

    def spawn(self):
        return self.real.spawn()

    def adopt(self, pid):
        self.adopted.append(pid)
        self.real.adopt(pid)

    def _step(self, name, pid):
        self.steps.append(name)
        if name not in self.skipped:
            getattr(self.real, name)(pid)


def _cancelled(tmp_path, group, steps=()):
    async def go():
        runner = JobRunner(group, graces=FAST)
        script = [*steps, {"emit": NOTICE}, {"spin": 60}]
        job = await runner.start("corpus sync", argv(tmp_path, script))
        reader = runner.attach(job, 0)
        await until(reader, lambda e: e["event"] == "notice")
        assert runner.cancel(job) and runner.cancel(job)
        found = await drained(reader)
        await job.stopper
        assert not runner.cancel(job)
        return job, found

    return run(go())


def test_a_group_member_left_after_the_leader_exits_dies_with_the_job(project, tmp_path):
    pids = tmp_path / "pids"
    group = _Slow(_jobs_process.platform_group(), set())
    job, _found = _cancelled(tmp_path, group, [{"stray": str(pids)}])
    (stray,) = kit.pids(pids)
    run(kit.gone(stray))
    assert group.steps == ["interrupt", "reap"]
    assert group.adopted == [job.process.pid]
    assert (job.outcome, job.exit_code) == ("interrupted", 130)


def test_the_group_is_reaped_once_the_leader_exits_before_the_job_ends(project, tmp_path):
    group = _Slow(_jobs_process.platform_group(), set())

    async def go():
        runner = JobRunner(group)
        job, _found = await _whole(runner, [{"exit": 0}], tmp_path)
        return job

    job = run(go())
    assert group.steps == ["reap"]
    assert job.state == "ended"


class _Seen:
    def __init__(self):
        self.steps = []

    def kill(self, pid):
        self.steps.append(("kill", pid))

    def reap(self, pid):
        self.steps.append(("reap", pid))


def test_kill_all_kills_a_live_leader_and_reaps_the_group_of_one_that_exited_unwatched():
    group = _Seen()
    runner = JobRunner(group)
    live, exited, ended = _job(), _job(), _job()
    exited.process.pid, exited.process.returncode = 8, 0
    ended.process.pid, ended.process.returncode, ended.state = 9, 0, "ended"
    runner.slots = {"sync": live, "assemble": exited, "other": ended}
    runner.kill_all()
    assert group.steps == [("kill", 7), ("reap", 8)]


@pytest.mark.parametrize(
    "skipped, steps",
    [
        ({"interrupt"}, ["interrupt", "terminate", "reap"]),
        ({"interrupt", "terminate"}, ["interrupt", "terminate", "kill", "reap"]),
    ],
)
def test_a_child_that_outlasts_a_step_meets_the_next(project, tmp_path, skipped, steps):
    group = _Slow(_jobs_process.platform_group(), skipped)
    job, found = _cancelled(tmp_path, group)
    assert group.steps == steps
    assert "cancelling" in [e["data"]["job"]["state"] for e in found if e["event"] == "job"]
    assert job.outcome == "stopped" and job.exit_code != 0


def test_cancel_interrupts_the_whole_group_which_ends_interrupted_with_130(project, tmp_path):
    pids = tmp_path / "pids"
    group = _Slow(_jobs_process.platform_group(), set())
    job, found = _cancelled(tmp_path, group, [{"pool": {"workers": 2, "pids": str(pids)}}])
    assert group.steps == ["interrupt", "reap"]
    assert (job.outcome, job.exit_code) == ("interrupted", 130)
    assert found[-2]["data"] == {"kind": "interrupted", "detail": "fake pool"}
    assert not any(kit.alive(pid) for pid in kit.pids(pids))


def test_cancel_before_any_pool_ends_interrupted_with_130(project, tmp_path):
    group = _Slow(_jobs_process.platform_group(), set())
    job, found = _cancelled(tmp_path, group)
    assert group.steps == ["interrupt", "reap"]
    assert (job.outcome, job.exit_code) == ("interrupted", 130)
    assert found[-2]["data"] == {"kind": "interrupted", "detail": "stopped by SIGINT"}


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX signals")
def test_a_child_ignoring_sigint_is_terminated_after_the_grace(project, tmp_path):
    group = _Slow(_jobs_process.platform_group(), set())
    job, _found = _cancelled(tmp_path, group, [{"ignore": ["SIGINT"]}])
    assert group.steps == ["interrupt", "terminate", "reap"]
    assert job.outcome == "stopped" and job.exit_code == -15


def test_stopping_closes_every_stream_stops_the_job_and_refuses_new_ones(project, tmp_path):
    async def go():
        runner = JobRunner(graces=FAST)
        job = await runner.start("corpus sync", argv(tmp_path, [{"emit": NOTICE}, {"spin": 60}]))
        reader = runner.attach(job, 0)
        await until(reader, lambda e: e["event"] == "notice")
        await runner.stop_all()
        found = await drained(reader)
        late = await drained(runner.attach(job, 0))
        with pytest.raises(Conflict, match="stopping"):
            await runner.start("corpus sync", argv(tmp_path, []))
        return job, found, late

    job, found, late = run(go())
    assert found[-1]["data"] == {"kind": "closed", "why": "server_stopping"}
    assert late == [found[-1]]
    assert job.state == "ended" and job.outcome == "interrupted"
    with runlock.pipeline_lock(_lock(project)):
        pass


def test_stopping_with_no_job_or_an_ended_one_does_nothing(project, tmp_path):
    async def go():
        runner = JobRunner()
        await runner.stop_all()
        other = JobRunner()
        await _whole(other, [], tmp_path)
        await other.stop_all()
        other.kill_all()
        runner.kill_all()

    run(go())


def test_kill_all_kills_the_whole_group_at_once(project, tmp_path):
    pids = tmp_path / "pids"

    async def go():
        runner = JobRunner()
        job = await runner.start(
            "corpus sync", argv(tmp_path, [{"pool": {"workers": 2, "pids": str(pids)}}])
        )
        reader = runner.attach(job, 0)
        await until(reader, lambda e: e["event"] == "notice")
        runner.kill_all()
        await job.ended.wait()
        return job

    job = run(go())
    assert job.outcome == "stopped"
    assert not any(kit.alive(pid) for pid in kit.pids(pids))
    with runlock.pipeline_lock(_lock(project)):
        pass


class _LateKill:
    def __init__(self, gate):
        self.real, self.gate, self.asked = _jobs_process.platform_group(), gate, []

    def __getattr__(self, name):
        return getattr(self.real, name)

    def kill(self, pid):
        self.asked.append(pid)
        self.gate.touch()


def test_a_line_the_child_writes_once_kill_all_began_never_names_the_outcome(project, tmp_path):
    gate = tmp_path / "killing"
    broke = {"kind": "error", "message": "a pool worker died first"}
    steps = [{"emit": NOTICE}, {"wait": str(gate)}, {"emit": broke}, {"wait": str(tmp_path / "x")}]

    async def go():
        group = _LateKill(gate)
        runner = JobRunner(group=group)
        job = await runner.start("corpus sync", argv(tmp_path, steps))
        reader = runner.attach(job, 0)
        await until(reader, lambda e: e["event"] == "notice")
        runner.kill_all()
        await until(reader, lambda e: e["event"] == "error")
        group.real.kill(job.process.pid)
        await job.ended.wait()
        return job, group

    job, group = run(go())
    assert group.asked == [job.process.pid]
    assert job.outcome == "stopped"


@pytest.mark.parametrize("group", [_jobs_process.PosixGroup, _jobs_process.WindowsGroup])
def test_a_stop_counts_as_a_kill_from_the_first_step_that_ends_processes(group):
    job = _job()
    seen = []

    class Steps:
        KILLS = group.KILLS

        def __getattr__(self, step):
            return lambda _pid: seen.append((step, job.killed))

    runner = JobRunner(group=Steps(), graces=(0.0, 0.0), poll=0.001)
    run(runner._escalate(job))
    assert seen == [(step, step in group.KILLS) for step in ("interrupt", "terminate", "kill")]


def test_pipes_a_leftover_process_holds_are_let_go_after_the_drain(project, tmp_path):
    async def go():
        runner = JobRunner(drain=0.2)
        job = await runner.start("corpus sync", argv(tmp_path, [{"orphan": 5}, {"exit": 0}]))
        await asyncio.wait_for(job.ended.wait(), 3)
        return job

    job = run(go())
    assert (job.outcome, job.exit_code) == ("stopped", 0)


def test_a_sync_and_an_assembly_run_at_once_each_in_its_own_lane(project, tmp_path):
    gate = tmp_path / "go"
    wait = [{"raw": "running\n"}, {"wait": str(gate)}]

    async def go():
        runner = JobRunner()
        sync = await runner.start("corpus sync", argv(tmp_path, wait))
        assembly = await runner.start(
            "draft book assemble", argv(tmp_path, wait, lock=False), subject="content/drafts/b"
        )
        await kit.under_way(sync, assembly)
        refused = []
        for verb, expected in (
            ("draft book assemble", "An assembly is already running"),
            ("enrich", "A sync or enrich is already running"),
        ):
            with pytest.raises(Conflict, match=expected) as raised:
                await runner.start(verb, argv(tmp_path, []))
            refused.append(str(raised.value))
        found = (
            runner.current,
            runner.slots["assemble"],
            runner.job(assembly.id),
            runner.job(sync.id),
        )
        gate.touch()
        await asyncio.gather(sync.ended.wait(), assembly.ended.wait())
        return sync, assembly, found, refused

    sync, assembly, found, refused = run(go())
    assert found == (sync, assembly, assembly, sync)
    assert refused == [_jobs.BUSY["assemble"], _jobs.BUSY["sync"]]
    assert (sync.snapshot()["subject"], assembly.snapshot()["subject"]) == (
        None,
        "content/drafts/b",
    )


def test_a_finished_assembly_frees_its_lane_and_leaves_the_sync_lane_alone(project, tmp_path):
    async def go():
        runner = JobRunner()
        first, _ = await _whole_in(runner, "draft book assemble", tmp_path)
        second, _ = await _whole_in(runner, "draft book assemble", tmp_path)
        return runner, first, second

    runner, first, second = run(go())
    assert first is not second and runner.current is None
    with pytest.raises(NotFound):
        runner.job(first.id)


async def _whole_in(runner, verb, directory):
    job = await runner.start(verb, argv(directory, []))
    return job, await drained(runner.attach(job, 0))


def test_stopping_the_server_stops_the_job_of_every_lane_and_kill_all_kills_them(project, tmp_path):
    async def go():
        runner = JobRunner(graces=FAST)
        steps = [{"raw": "running\n"}, {"spin": 60}]
        sync = await runner.start("corpus sync", argv(tmp_path, steps))
        assembly = await runner.start("draft book assemble", argv(tmp_path, steps, lock=False))
        await kit.under_way(sync, assembly)
        await runner.stop_all()
        return sync, assembly

    sync, assembly = run(go())
    assert (sync.state, assembly.state) == ("ended", "ended")
    assert {sync.outcome, assembly.outcome} <= {"interrupted", "stopped"}


def test_kill_all_reaches_the_assembly_too(project, tmp_path):
    async def go():
        runner = JobRunner()
        assembly = await runner.start("draft book assemble", argv(tmp_path, [{"spin": 60}]))
        runner.kill_all()
        await assembly.ended.wait()
        return assembly

    assert run(go()).outcome == "stopped"


def test_the_hook_is_called_with_the_lane_before_a_job_starts(tmp_path):
    called = []

    async def start(verb):
        runner = JobRunner()
        runner.before = called.append
        job = await runner.start(verb, [sys.executable, "-c", ""])
        await job.ended.wait()

    for verb in ("draft book assemble", "corpus sync", "enrich"):
        run(start(verb))
    assert called == ["assemble", "sync", "sync"]
