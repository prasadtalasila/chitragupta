import asyncio
import contextlib
import errno
import http.client
import io
import json
import os
import socket
import tarfile
import threading
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from chitragupta.core import config
from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _executor, _guards, _server, _spare
from chitragupta.webapp._app import build_app
from tests.archive_kit import cut, huge, tar_of, tar_with
from tests.webapp.authored import BASE, HEADERS, SURVEY
from tests.webapp.conftest import AUTH, PORT, TOKEN, posting_client

UPLOAD = "/api/draft/dossier/backups/upload"
WAIT = 60


@pytest.fixture
def backup(tmp_path_factory):
    path = tar_of(
        tmp_path_factory.mktemp("sent") / "sent.tar.gz",
        "drafts/dt-overview/survey.md",
        "drafts/other/ch.md",
    )
    return path.read_bytes()


@pytest.fixture
def app(project, app_dir, sessions):
    built = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    yield built
    built.app.state.spares.close()
    built.app.state.core.shutdown(wait=True)


def _root():
    return sorted(path.name for path in config.PROJECT_ROOT.iterdir())


def _send(client, data, name="drafts-x.tar.gz", **asked):
    return client.post(UPLOAD, content=data, params={"name": name, **asked}, headers=HEADERS)


def _kept(name):
    return {"archive": name, "said": f"The file is kept in the project folder: {name}."}


def _told(answer):
    return answer.json()["refusal"]["message"]


def _made(tmp_path_factory, make, *args):
    path = tmp_path_factory.mktemp("made") / "made.tar.gz"
    make(path, *args)
    return path.read_bytes()


def test_a_backup_is_kept_under_its_name(project, client, backup):
    before = _root()
    answer = _send(client, backup, draft=SURVEY)
    assert (answer.status_code, answer.json()) == (200, _kept("drafts-x.tar.gz"))
    assert (project / "drafts-x.tar.gz").read_bytes() == backup
    assert _root() == sorted([*before, "drafts-x.tar.gz"])


def test_another_name_is_made_one_restore_accepts(project, client, backup):
    kept = _send(client, backup, "My backup.tar.gz").json()["archive"]
    assert kept == "drafts-my-backup.tar.gz"
    said = client.post(
        "/api/confirm",
        json={"route": "/api/draft/dossier/restore/force", "body": {"archive": kept}},
        headers=HEADERS,
    )
    assert said.status_code == 200, said.text


def test_a_taken_name_is_never_replaced(project, client, backup):
    (project / "drafts-x.tar.gz").write_bytes(b"mine")
    assert _send(client, backup).json() == _kept("drafts-x-2.tar.gz")
    assert (project / "drafts-x.tar.gz").read_bytes() == b"mine"


def test_one_that_lacks_the_draft_is_refused_by_name(project, client, tmp_path_factory):
    before = _root()
    answer = _send(client, _made(tmp_path_factory, tar_of, "drafts/other/ch.md"), draft=SURVEY)
    assert answer.status_code == 422
    assert _told(answer) == "This backup does not hold dt-overview/survey. It holds: other/ch."
    assert _root() == before


def test_without_a_draft_any_backup_is_taken(project, client, tmp_path_factory):
    answer = _send(client, _made(tmp_path_factory, tar_of, "drafts/other/ch.md"))
    assert answer.status_code == 200, answer.text


def _link():
    info = tarfile.TarInfo("drafts/a.md")
    info.type, info.linkname = tarfile.SYMTYPE, "/etc/passwd"
    return info


def _plain_tar(path):
    with tarfile.open(path, "w") as tar:
        tar.addfile(tarfile.TarInfo("drafts/a.md"), io.BytesIO())


def _cut_off(path):
    cut(tar_of(path, "drafts/a.md"))


@pytest.mark.parametrize(
    "make, args, told",
    [
        (Path.write_bytes, [b"some notes"], "This file cannot be read as a backup: not a gzip"),
        (Path.write_bytes, [b""], "This file cannot be read as a backup: empty file"),
        (_plain_tar, [], "This file cannot be read as a backup: not a gzip file"),
        (_cut_off, [], "This file cannot be read as a backup: Compressed file ended"),
        (tar_of, [_link()], "'drafts/a.md' is not a regular file"),
        (tar_of, ["drafts/a.md", "/etc/cron.d/x"], "'/etc/cron.d/x' escapes"),
        (tar_of, ["drafts/a.md", "papers/x.pdf"], "'papers/x.pdf' is not under"),
        (tar_of, ["rendered/a.pdf"], "This backup holds no drafts."),
        (tar_of, ["drafts/a\x1bb.md"], r"'drafts/a\x1bb.md' has a control character"),
        (tar_of, ["drafts/a\nb.md"], r"'drafts/a\nb.md' has a control character"),
        (tar_of, ["drafts/a\x9bb.md"], r"'drafts/a\x9bb.md' has a control character"),
        (tar_of, ["drafts/z", "drafts/z/b.md"], "'drafts/z' is a file and a folder"),
        (tar_of, ["drafts/" + "x" * 300], f"'drafts/{'x' * 53}'... is too long a name"),
        (tar_with, [{"drafts/a.md": b"", "tokens.jsonl": b"?"}], "tokens.jsonl line 1 in the"),
        (huge, [], "It unpacks to more than 2 GB"),
    ],
)
def test_what_is_not_a_backup_is_refused_and_leaves_nothing(
    project, client, tmp_path_factory, make, args, told
):
    before = _root()
    answer = _send(client, _made(tmp_path_factory, make, *args))
    assert answer.status_code == 422
    assert _told(answer).startswith(told)
    assert _root() == before


@pytest.mark.parametrize(
    "query",
    [
        "",
        "name=",
        f"name={'x' * 513}",
        "name=a&name=b",
        "name=a&force=true",
        "name=a&draft=content/drafts/../x.md",
        "name=a&draft=papers/x.md",
    ],
)
def test_a_bad_query_is_refused_before_the_file_is_read(project, client, backup, query):
    before = _root()
    answer = client.post(f"{UPLOAD}?{query}", content=backup, headers=HEADERS)
    assert answer.status_code == 422
    assert _root() == before


def test_it_needs_the_token_and_the_origin(project, client, backup):
    before = _root()
    asked = {"params": {"name": "drafts-x.tar.gz"}, "content": backup}
    assert client.post(UPLOAD, headers={"Origin": BASE}, **asked).status_code == 401
    assert client.post(UPLOAD, headers=AUTH, **asked).status_code == 403
    assert _root() == before


def test_a_changed_config_file_is_said_before_the_file_is_read(app, monkeypatch):
    def moved(_core):
        raise Conflict("config.toml changed")

    async def unread():
        raise AssertionError("the body was read")

    monkeypatch.setattr(_executor, "refuse_if_moved", moved)
    before = _root()
    status, body = asyncio.run(_posted(app, unread, 10))
    assert (status, body["refusal"]["message"]) == (409, "config.toml changed")
    assert _root() == before


def test_a_start_sweeps_what_a_killed_webapp_left(project, app):
    old = project / f".upload-{'0' * 32}.tmp"
    old.write_bytes(b"part")
    os.utime(old, (1, 1))
    with TestClient(app, base_url=BASE):
        assert not old.exists()


def test_a_sweep_that_fails_is_logged_and_the_webapp_starts(app, monkeypatch, caplog):
    def denied():
        raise PermissionError(errno.EACCES, "Permission denied")

    monkeypatch.setattr(_executor, "sweep_uploads", denied)
    with TestClient(app, base_url=BASE) as started:
        assert started.get("/api/status", headers=AUTH).status_code == 200
    assert "An unfinished upload could not be removed" in caplog.text


async def _posted(app, receive, length):
    sent = []

    async def send(message):
        sent.append(message)

    headers = {**HEADERS, "Host": f"127.0.0.1:{PORT}", "Content-Length": str(length)}
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "http",
        "path": UPLOAD,
        "raw_path": UPLOAD.encode(),
        "root_path": "",
        "query_string": b"name=drafts-x.tar.gz",
        "headers": [(name.lower().encode(), value.encode()) for name, value in headers.items()],
    }
    await app(scope, receive, send)
    return sent[0]["status"], json.loads(sent[1]["body"])


def _receiving(*messages):
    waiting = iter(messages)

    async def receive():
        return next(waiting)

    return receive


def _part(body):
    return {"type": "http.request", "body": body, "more_body": True}


GONE = {"type": "http.disconnect"}


def test_the_body_is_counted_whatever_its_length_says(app, monkeypatch):
    monkeypatch.setitem(_guards.BODY_LIMITS, UPLOAD, 100)
    before = _root()
    status, body = asyncio.run(_posted(app, _receiving(_part(b"x" * 60), _part(b"x" * 60)), 10))
    assert status == 413
    assert body["refusal"]["message"].startswith("The file is larger than 200 MB")
    assert _root() == before


def test_nothing_is_left_when_the_page_closes_part_way(app, backup):
    before = _root()
    seen = []

    async def receive():
        seen.append(_root())
        return _part(backup[:50]) if len(seen) == 1 else GONE

    status, body = asyncio.run(_posted(app, receive, len(backup)))
    assert (status, body["refusal"]["message"]) == (409, _spare.LEFT)
    (made,) = set(seen[1]) - set(before)
    assert made.startswith(".")
    assert _root() == before


class _Full(io.BytesIO):
    def write(self, _data):
        raise OSError(errno.ENOSPC, "No space left on device")


FULL = (
    "The file could not be saved in the project folder: No space left on device. Nothing was kept."
)


def test_a_full_disk_is_said_and_leaves_nothing(project, client, backup, monkeypatch):
    before, opened = _root(), Path.open

    def full(self, mode="r", **kwargs):
        opened(self, mode, **kwargs).close()
        return _Full()

    with monkeypatch.context() as patched:
        patched.setattr(Path, "open", full)
        answer = _send(client, backup)
    assert (answer.status_code, _told(answer)) == (422, FULL)
    assert _root() == before


def test_a_disk_full_at_the_last_step_is_said_and_leaves_nothing(
    project, client, backup, monkeypatch
):
    before = _root()

    def full(*args):
        raise OSError(errno.ENOSPC, "No space left on device")

    monkeypatch.setattr("chitragupta.core.draft.dossier._archive_name.os.replace", full)
    answer = _send(client, backup)
    assert (answer.status_code, _told(answer)) == (422, FULL)
    assert _root() == before


def test_two_of_one_name_at_once_are_both_kept(app, backup):
    async def body():
        async with posting_client(app) as client:
            return await asyncio.gather(_send(client, backup), _send(client, backup))

    kept = sorted(answer.json()["archive"] for answer in asyncio.run(body()))
    assert kept == ["drafts-x-2.tar.gz", "drafts-x.tar.gz"]
    assert all((config.PROJECT_ROOT / name).read_bytes() == backup for name in kept)


class _Checking:
    def __init__(self):
        self.started, self.release = threading.Event(), threading.Event()

    def __call__(self, _fn, _kwargs):
        self.started.set()
        assert self.release.wait(WAIT)


@pytest.fixture
def checking(app, monkeypatch):
    held = _Checking()
    monkeypatch.setattr(app.app.state.spares, "run", held)
    yield held
    held.release.set()


async def _once(happened):
    deadline = time.monotonic() + WAIT
    while not happened():
        assert time.monotonic() < deadline
        await asyncio.sleep(0.01)


def test_a_long_check_holds_neither_the_server_nor_the_quick_reads(app, backup, checking):
    async def body():
        async with posting_client(app) as client:
            sending = asyncio.create_task(_send(client, backup))
            await _once(checking.started.is_set)
            quick = await _executor.submit(app.app.state.core, threading.current_thread)
            busy = not sending.done()
            checking.release.set()
            return quick, busy, await sending

    quick, busy, answer = asyncio.run(body())
    assert busy and quick.name == f"{_executor.THREAD_NAME}_0"
    assert answer.status_code == 200


def test_a_page_closed_during_the_check_leaves_nothing_once_the_check_ends(app, backup, checking):
    before = _root()

    async def body():
        sent = [{"type": "http.request", "body": backup, "more_body": False}]

        async def receive():
            if sent:
                return sent.pop()
            await _once(checking.started.is_set)
            return GONE

        answer = await _posted(app, receive, len(backup))
        during = _root()
        checking.release.set()
        await _once(lambda: _root() == before)
        return answer, during

    (status, _), during = asyncio.run(body())
    assert status == 409
    (made,) = set(during) - set(before)
    assert made.startswith(".")


@pytest.fixture
def live(project, app_dir, sessions):
    sock = _server.bind_socket(0)
    port = sock.getsockname()[1]
    server = _server.make_server(
        build_app(port=port, token=TOKEN, static_dir=app_dir, sessions=sessions)
    )
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    asyncio.run(_once(lambda: server.started))
    yield port
    server.should_exit = True
    thread.join(timeout=WAIT)
    sock.close()


def _wire_headers(port, length):
    return {**AUTH, "Origin": f"http://127.0.0.1:{port}", "Content-Length": str(length)}


def test_a_file_past_the_other_routes_limit_is_taken_on_the_wire(live, tmp_path_factory):
    path = tmp_path_factory.mktemp("large") / "large.tar.gz"
    data = bytes(range(256)) * (_guards.MAX_BODY // 128)
    with tarfile.open(path, "w:gz", compresslevel=0) as tar:
        info = tarfile.TarInfo("drafts/a.md")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    sent = path.read_bytes()
    with contextlib.closing(http.client.HTTPConnection("127.0.0.1", live, timeout=WAIT)) as conn:
        conn.request("POST", f"{UPLOAD}?name=a.tar.gz", sent, _wire_headers(live, len(sent)))
        answer = conn.getresponse()
        assert (answer.status, json.loads(answer.read())) == (200, _kept("drafts-a.tar.gz"))
    assert (config.PROJECT_ROOT / "drafts-a.tar.gz").read_bytes() == sent


def test_a_connection_broken_part_way_leaves_nothing_on_the_wire(live, backup):
    before = _root()
    lines = [f"POST {UPLOAD}?name=a.tar.gz HTTP/1.1", f"Host: 127.0.0.1:{live}"]
    lines += [f"{name}: {value}" for name, value in _wire_headers(live, 1_000_000).items()]
    with socket.create_connection(("127.0.0.1", live), timeout=WAIT) as conn:
        conn.sendall("\r\n".join([*lines, "", ""]).encode("latin-1") + backup)
        asyncio.run(_once(lambda: _root() != before))
    asyncio.run(_once(lambda: _root() == before))
