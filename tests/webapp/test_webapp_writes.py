import asyncio
import shutil
import dataclasses
import threading

import pytest
from fastapi.testclient import TestClient

from chitragupta.core import config
from chitragupta.core.draft import dossier, render_output
from chitragupta.core.draft.dossier.archive import name as _archive_name
from chitragupta.core.draft.dossier.archive.name import free_archive_name
from chitragupta.core.policy.scope import UNRESTRICTED
from chitragupta.core.refusals import OutsideProject
from chitragupta.webapp import _executor
from chitragupta.webapp._app import build_app
from chitragupta.webapp import _runs
from chitragupta.webapp._routes import _writes, draft_writes, project_writes, review_writes
from tests.fixed_day import DAY, fix_day
from tests.webapp.agent.agent_app import eventually
from tests.webapp.conftest import AUTH, PORT, TOKEN, posting_client

BASE = f"http://127.0.0.1:{PORT}"
HEADERS = {**AUTH, "Origin": BASE}
RENDER = "/api/draft/render"
DRAFT = "content/drafts/a.md"
WAIT = 10


class Held:
    def __init__(self):
        self.calls = []
        self.started = threading.Event()
        self.release = threading.Event()

    def __call__(self, *, write_scope=None, **arguments):
        self.calls.append((arguments, write_scope, threading.current_thread().name))
        self.started.set()
        assert self.release.wait(WAIT)
        return {"output": arguments["input_path"]}


@pytest.fixture
def root(tmp_path, monkeypatch):
    found = tmp_path / "project"
    (found / "content" / "drafts").mkdir(parents=True)
    monkeypatch.setattr(config, "PROJECT_ROOT", found)
    for name in ("RENDERED_DIR", "REVIEW_DIR", "DOSSIERS_DIR"):
        folder = name.removesuffix("_DIR").lower()
        monkeypatch.setattr(config, name, found / "content" / folder)
    monkeypatch.chdir(found)
    return found


@pytest.fixture
def held(monkeypatch, root):
    builder = Held()
    render = next(r for r in draft_writes.ROUTES if r.path == "/api/draft/render")
    route = dataclasses.replace(render, builder=builder)
    monkeypatch.setattr(draft_writes, "ROUTES", (route,))
    return builder


@pytest.fixture
def app(held, app_dir, sessions):
    built = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    yield built
    held.release.set()
    built.app.state.core.shutdown(wait=True)


async def _started(held):
    assert await asyncio.to_thread(held.started.wait, WAIT)


async def _released(app):
    while app.app.state.writing:
        await asyncio.sleep(0.01)


def test_a_second_request_for_an_output_in_flight_is_503_and_the_first_answers(app, held):
    async def body():
        async with posting_client(app) as client:
            first = asyncio.create_task(client.post(RENDER, json={"input_path": DRAFT}))
            await _started(held)
            second = await client.post(RENDER, json={"input_path": f"./{DRAFT}"})
            held.release.set()
            return await first, second

    first, second = asyncio.run(body())
    assert first.status_code == 200 and first.json() == {"output": DRAFT}
    assert second.status_code == 503
    assert second.json() == {"refusal": {"reason": "busy", "message": _runs.BUSY, "exit_code": 1}}
    assert len(held.calls) == 1


def test_the_output_is_free_again_once_its_call_returns(app, held):
    held.release.set()
    with TestClient(app, base_url=BASE, headers=HEADERS) as client:
        answers = [client.post(RENDER, json={"input_path": DRAFT}) for _ in range(2)]
    assert [answer.status_code for answer in answers] == [200, 200]
    assert len(app.app.state.writing) == 0


def test_a_client_that_leaves_holds_the_output_until_its_call_ends(app, held):
    async def body():
        async with posting_client(app) as client:
            left = asyncio.create_task(client.post(RENDER, json={"input_path": DRAFT}))
            await _started(held)
            left.cancel()
            await asyncio.gather(left, return_exceptions=True)
            again = await client.post(RENDER, json={"input_path": DRAFT})
            held.release.set()
            await _released(app)
            after = await client.post(RENDER, json={"input_path": DRAFT})
            return again, after

    again, after = asyncio.run(body())
    assert again.status_code == 503
    assert after.status_code == 200
    assert len(held.calls) == 2


def test_another_output_queues_behind_the_first_on_the_one_core_thread(app, held):
    async def body():
        async with posting_client(app) as client:
            first = asyncio.create_task(client.post(RENDER, json={"input_path": DRAFT}))
            await _started(held)
            other = asyncio.create_task(
                client.post(RENDER, json={"input_path": DRAFT, "output_format": "md"})
            )
            await eventually(lambda: app.app.state.core._work_queue.qsize() == 1)
            held.release.set()
            return await first, await other

    answers = asyncio.run(body())
    assert [answer.status_code for answer in answers] == [200, 200]
    assert {thread for _, _, thread in held.calls} == {f"{_executor.THREAD_NAME}_0"}


def test_the_call_runs_unrestricted_with_the_arguments_the_route_builds(app, held, root):
    (root / "styles").mkdir()
    (root / "styles" / "x.csl").write_text("<style/>", encoding="utf-8")
    held.release.set()
    with TestClient(app, base_url=BASE, headers=HEADERS) as client:
        client.post(RENDER, json={"input_path": DRAFT, "csl": "styles/x.csl", "fragment": True})
    ((arguments, write_scope, _),) = held.calls
    assert write_scope == UNRESTRICTED
    assert arguments == {"input_path": DRAFT, "fragment": True, "csl": "styles/x.csl"}


@pytest.mark.parametrize(
    "body, field",
    [
        ({"input_path": DRAFT, "write": True}, "write"),
        ({"input_path": DRAFT, "output_dir": "content/drafts"}, "output_dir"),
        ({"input_path": DRAFT, "output_format": "pdf/../x"}, "output_format"),
        ({"input_path": DRAFT, "output_format": "pdf,docx"}, "output_format"),
        ({"input_path": DRAFT, "output_format": "x" * 17}, "output_format"),
        ({"input_path": "x" * 513}, "input_path"),
        ({"input_path": ""}, "input_path"),
        ({}, "input_path"),
        ({"input_path": DRAFT, "fragment": "maybe"}, "fragment"),
    ],
)
def test_a_body_the_cli_would_refuse_is_422_naming_its_field_before_the_core(
    app, held, body, field
):
    with TestClient(app, base_url=BASE, headers=HEADERS) as client:
        response = client.post(RENDER, json=body)
    assert response.status_code == 422
    assert [entry["loc"] for entry in response.json()["detail"]] == [["body", field]]
    assert held.calls == []


def test_omitting_solutions_outside_a_tex_fragment_is_422_before_the_core(app, held):
    with TestClient(app, base_url=BASE, headers=HEADERS) as client:
        response = client.post(RENDER, json={"input_path": DRAFT, "omit_solutions": True})
    assert response.status_code == 422
    assert "omit_solutions needs fragment" in response.text
    assert held.calls == []


def test_a_body_that_is_not_json_is_422_before_the_core(app, held):
    with TestClient(app, base_url=BASE, headers=HEADERS) as client:
        response = client.post(RENDER, content=b"{", headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    assert held.calls == []


@pytest.mark.parametrize("field", ["input_path", "csl", "index_terms"])
def test_a_path_outside_the_project_is_403_before_the_core(app, held, field):
    body = {"input_path": DRAFT, field: "../outside.md"}
    with TestClient(app, base_url=BASE, headers=HEADERS) as client:
        response = client.post(RENDER, json=body)
    assert response.status_code == 403
    assert response.json()["refusal"]["message"] == f"`{field}` resolves outside the project."
    assert held.calls == [] and len(app.app.state.writing) == 0


@pytest.mark.parametrize("field", ["csl", "index_terms"])
@pytest.mark.parametrize("output_format", ["md", "tex"])
def test_a_file_that_is_not_there_is_404_by_its_field_before_the_core(
    app, held, field, output_format
):
    body = {"input_path": DRAFT, "output_format": output_format, field: "content/none.x"}
    with TestClient(app, base_url=BASE, headers=HEADERS) as client:
        response = client.post(RENDER, json=body)
    assert response.status_code == 404
    refusal = response.json()["refusal"]
    assert refusal["reason"] == "not_found"
    assert refusal["message"] == f"`{field}` names no file: content/none.x."
    assert held.calls == []


def test_the_shipped_style_and_a_term_table_that_is_there_are_let_through(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "terms.json").write_text("{}", encoding="utf-8")
    render = next(r for r in draft_writes.ROUTES if r.path == RENDER)
    body = {"input_path": DRAFT, "csl": "assets/csl/ieee.csl", "index_terms": "terms.json"}
    built = {fmt: render.arguments(render.body(**body, output_format=fmt)) for fmt in ("md", "tex")}
    assert built["tex"]["csl"] == "assets/csl/ieee.csl"
    assert built["tex"]["index_terms"] == "terms.json"
    assert "index_terms" not in built["md"]


def test_a_changed_config_file_is_409_and_claims_no_output(app, held, tmp_path, monkeypatch):
    path = tmp_path / "config.toml"
    path.write_text("x = 1\n", encoding="utf-8")
    monkeypatch.setattr(app.app.state.core, "config_path", path)
    with TestClient(app, base_url=BASE, headers=HEADERS) as client:
        response = client.post(RENDER, json={"input_path": DRAFT})
    assert response.json()["refusal"]["message"] == _executor.CONFIG_CHANGED
    assert held.calls == [] and len(app.app.state.writing) == 0


def test_a_cancelled_call_frees_its_output_too():
    async def body():
        writing = _runs.InFlight()
        future = asyncio.get_running_loop().create_future()
        future.add_done_callback(_writes._released(writing.claim("key", DRAFT, RENDER, ())))
        future.cancel()
        await asyncio.sleep(0)
        return list(writing)

    assert asyncio.run(body()) == []


def _diff_route():
    return next(route for route in draft_writes.ROUTES if route.path == "/api/draft/diff")


@pytest.mark.parametrize("against", ["2", "first draft", "content/drafts/gone.md"])
def test_against_naming_no_file_reaches_the_core_as_a_snapshot_reference(root, against):
    route = _diff_route()
    arguments = route.arguments(route.body(draft=DRAFT, against=against))
    assert arguments == {"draft": DRAFT, "against": against, "output_format": "md"}


def test_against_naming_a_file_in_the_project_is_confined(root):
    (root / "content" / "drafts" / "old.md").write_text("# Old\n", encoding="utf-8")
    route = _diff_route()
    body = route.body(draft=DRAFT, against=str(root / "content" / "drafts" / "old.md"))
    assert route.arguments(body)["against"] == "content/drafts/old.md"


@pytest.mark.parametrize("spelling", ["../old.md", "absolute"])
def test_against_naming_a_file_outside_the_project_is_refused(root, spelling):
    outside = root.parent / "old.md"
    outside.write_text("# Old\n", encoding="utf-8")
    against = str(outside) if spelling == "absolute" else spelling
    route = _diff_route()
    with pytest.raises(OutsideProject, match="^`against` resolves outside the project.$"):
        route.arguments(route.body(draft=DRAFT, against=against))


@pytest.mark.parametrize(
    "path, body, field",
    [
        ("/api/review/agenda", {"draft": DRAFT, "accept": ["a1"]}, "accept"),
        ("/api/review/agenda", {"draft": DRAFT, "formats": ["html"]}, "formats"),
        ("/api/review/agenda", {"draft": DRAFT, "formats": []}, "formats"),
        ("/api/review/agenda", {"draft": DRAFT, "formats": ["md"] * 4}, "formats"),
        ("/api/review/agenda/baseline", {"draft": DRAFT}, "baseline"),
        ("/api/review/coverage/write", {"draft": DRAFT, "queries": ["q"], "write": False}, "write"),
        ("/api/review/coverage/write", {"draft": DRAFT, "queries": [""]}, "queries"),
        ("/api/review/synthesis/write", {"draft": DRAFT, "unit": "chapter"}, "unit"),
        ("/api/review/verbatim/scan/write", {"draft": DRAFT, "gap": -1}, "gap"),
        ("/api/draft/diff/redline", {"draft": DRAFT, "output_format": "md"}, "output_format"),
        ("/api/draft/dossier/sections/write", {"draft": DRAFT, "citekeys": False}, "citekeys"),
    ],
)
def test_a_selector_or_a_bad_value_in_any_body_is_422_before_the_core(client, path, body, field):
    response = client.post(path, json=body, headers=HEADERS)
    assert response.status_code == 422
    assert {tuple(entry["loc"][:2]) for entry in response.json()["detail"]} == {("body", field)}


@pytest.mark.parametrize("path", ["/api/review/agenda/baseline", "/api/review/digest/baseline"])
def test_a_baseline_outside_the_project_is_403_before_the_core(client, root, path):
    response = client.post(path, json={"draft": DRAFT, "baseline": "/etc/passwd"}, headers=HEADERS)
    assert response.status_code == 403
    assert response.json()["refusal"]["message"] == "`baseline` resolves outside the project."


def _route(path):
    modules = (draft_writes, review_writes, project_writes)
    return next(route for module in modules for route in module.ROUTES if route.path == path)


def test_the_archive_takes_the_clis_default_name_at_the_root_from_anywhere(root, monkeypatch):
    route = _route("/api/draft/dossier/export")
    fix_day(monkeypatch, _archive_name)
    named = free_archive_name(["dt"]).as_posix()
    assert route.arguments(route.body(names=["dt"])) == {"names": ["dt"], "with_rendered": False}
    monkeypatch.chdir(root / "content" / "drafts")
    assert route.arguments(route.body(names=["dt"]))["out"] == f"../../{named}"
    (root / named).write_bytes(b"")
    later = named.replace(".tar.gz", "-2.tar.gz")
    assert route.arguments(route.body(names=["dt"]))["out"] == f"../../{later}"


def test_the_archive_of_one_version_is_named_for_it_from_anywhere(root, monkeypatch):
    route = _route("/api/draft/dossier/export")
    monkeypatch.setattr(config, "DRAFTS_DIR", root / "content" / "drafts")
    draft = root / DRAFT
    draft.write_text("one", encoding="utf-8")
    dossier.init(draft, "survey")
    dossier.take(draft, trigger="manual", label="first", with_dossier=True)
    asked = {"names": ["a"], "with_rendered": False, "at": "first"}
    assert route.arguments(route.body(names=["a"], at="first")) == asked
    monkeypatch.chdir(root / "content" / "drafts")
    fix_day(monkeypatch, _archive_name)
    named = f"../../drafts-a-v001-{DAY}.tar.gz"
    assert route.arguments(route.body(names=["a"], at="first")) == {**asked, "out": named}


@pytest.mark.parametrize(
    "path", ["../book.tex", "content/rendered/../../../book.tex", "/etc/book.tex"]
)
def test_the_union_of_a_book_outside_the_project_is_403_before_the_core(client, root, path):
    response = client.post("/api/review/union/write", json={"draft": path}, headers=HEADERS)
    assert response.status_code == 403
    assert response.json()["refusal"]["message"] == "`draft` resolves outside the project."


@pytest.mark.parametrize("name", ["../drafts", "../../../etc", "/etc"])
def test_a_dossier_name_outside_the_dossiers_is_refused(root, name):
    route = _route("/api/draft/dossier/export")
    with pytest.raises(OutsideProject, match="^`names` resolves outside the dossiers folder.$"):
        route.arguments(route.body(names=["dt", name]))


@pytest.mark.parametrize(
    "path, body, field",
    [
        (
            "/api/draft/registry/build/back-matter",
            {"book": "content/drafts/b", "glossary": "content/drafts/b/glossary.tex"},
            "glossary",
        ),
        (
            "/api/draft/registry/build/back-matter",
            {"book": "content/drafts/b", "index": "content/review/b/index.tex"},
            "index",
        ),
        ("/api/draft/registry/index", {"book": "content/drafts/b", "idx": "book.idx"}, "idx"),
        ("/api/corpus/discover/out", {"phrase": ["twin"], "out": "content/drafts/a.md"}, "out"),
        ("/api/corpus/discover/out", {"out": "config.toml"}, "out"),
    ],
)
def test_an_output_path_outside_its_mirror_is_refused(root, path, body, field):
    route = _route(path)
    with pytest.raises(OutsideProject, match=f"^`{field}` resolves outside the "):
        route.arguments(route.body(**body))


def test_an_overview_makes_the_folder_it_is_written_to(root):
    route = _route("/api/corpus/discover/out")
    out = "content/rendered/topic-overview-twin.md"
    shutil.rmtree(root / "content/rendered", ignore_errors=True)
    route.arguments(route.body(phrase=["twin"], out=out))
    assert (root / "content/rendered").is_dir()


def test_back_matter_with_none_of_the_three_is_422(client):
    response = client.post(
        "/api/draft/registry/build/back-matter", json={"book": "b"}, headers=HEADERS
    )
    assert response.status_code == 422
    assert "Name at least one of glossary, notation, index and solutions." in response.text


@pytest.mark.parametrize(
    "given, formats",
    [
        ("md, pdf,", ["md", "pdf"]),
        ("tex", ["tex"]),
        (["md", "tex"], ["md", "tex"]),
        (None, ["md", "tex", "pdf"]),
    ],
)
def test_formats_are_a_list_or_the_clis_comma_separated_text(root, given, formats):
    route = _route("/api/review/agenda")
    body = route.body(draft=DRAFT, **({} if given is None else {"formats": given}))
    assert route.arguments(body)["formats"] == formats


def test_the_webapp_and_the_core_render_accept_the_same_formats():
    (constraint,) = draft_writes.Format.__metadata__
    assert constraint.pattern == f"^{render_output._PLAIN_FORMAT_RE.pattern}$"
