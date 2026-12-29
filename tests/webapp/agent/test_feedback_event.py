import asyncio
import json
import logging

import pytest

from chitragupta.core import config
from chitragupta.core.draft import authorship
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.review import feedback
from chitragupta.core.review.feedback._rewrite_evidence import MAX_EVIDENCE
from chitragupta.webapp.agent import _feedback
from chitragupta.webapp.agent._feedback import rechecked
from chitragupta.webapp.agent.draft_binding import inline
from tests.webapp.agent.agent_app import answer, opened, prompt, served, steps
from tests.webapp.agent.bound_app import FAILING, bound_agent, choose
from tests.webapp.agent.test_session import _drained
from tests.webapp.agent.test_session_tokens import _made
from tests.webapp.authored import SURVEY
from tests.webapp.conftest import project  # noqa: F401

SYNC = "sample_dt_sync_2023"
SECTION = "2. Keeping the twin true"
QUOTE = (
    "Threshold push matched that volume but produced the study's two worst staleness "
    "excursions, both during slow thermal drift that never crossed its configured delta "
    f"[@{SYNC}]."
)
REWRITE = f"Threshold push matched that volume, yet it missed slow thermal drift [@{SYNC}]."
COMMENTS = [
    {"kind": "rewrite", "quote": QUOTE, "text": REWRITE},
    {"kind": "note", "quote": "Trust is behavioural as much as technical.", "text": "Say how."},
]
WHERE = ("codex", "s1")


def printed(comments=None, section=SECTION, draft=SURVEY, **more):
    raw = {"section": section, "comments": comments or COMMENTS, **more}
    (dossier_dir(config.PROJECT_ROOT / draft) / "feedback.json").write_text(
        json.dumps(raw), encoding="utf-8"
    )
    return json.dumps(feedback.build_feedback(draft), indent=2)


def result(output, ok=True):
    fields = {"call": "c1", "ok": ok, "output": output, "truncated": False}
    return {"kind": "result", "seq": 0, "agent": None, **fields}


def test_the_commands_output_is_checked_again_and_becomes_the_event(project):  # noqa: F811
    output = printed()
    found = rechecked(output, WHERE)
    assert (found["draft"], found["section"]) == (SURVEY, SECTION)
    assert found["comments"] == json.loads(output)["comments"]
    assert (found["run"]["harness"], found["run"]["session"]) == WHERE


def test_the_run_is_this_sessions_open_one_whatever_the_output_says(project):  # noqa: F811
    authorship.start(config.PROJECT_ROOT / SURVEY, authorship.Run(*WHERE))
    document = json.loads(printed())
    document["run"] = {"id": "r" + "f" * 12, "harness": "opencode", "session": "other"}
    first = rechecked(json.dumps(document, indent=2), WHERE)["run"]
    assert first == rechecked(json.dumps(document, indent=2), WHERE)["run"]
    assert first["id"] != "r" + "f" * 12 and (first["harness"], first["session"]) == WHERE


def test_words_around_the_document_do_not_hide_it(project):  # noqa: F811
    output = "[warning] {not it}\n{\n  broken\n" + printed() + "\nexit 0\n"
    assert len(rechecked(output, WHERE)["comments"]) == 2


def test_a_section_whose_title_repeats_keeps_its_line(project):  # noqa: F811
    path = config.PROJECT_ROOT / SURVEY
    path.write_text(path.read_text("utf-8") + f"\n## {SECTION}\n\nMore words.\n", encoding="utf-8")
    line = path.read_text("utf-8").split("\n").index(f"## {SECTION}") + 1
    assert rechecked(printed(line=line), WHERE) is not None


def test_a_document_no_command_printed_shows_no_unknown_key(project):  # noqa: F811
    document = json.loads(printed())
    for comment in document["comments"]:
        comment["text"] = "See [@not_in_ledger_2020]."
    assert rechecked(json.dumps(document), WHERE) is None


@pytest.mark.parametrize(
    "change",
    [
        {"draft": "content/drafts/../../config.toml"},
        {"draft": "content/dossiers/dt-overview/survey/scope.md"},
        {"draft": "content/drafts/dt-overview/gone.md"},
        {"draft": 7},
        {"section": "Nowhere"},
        {"comments": []},
        {"comments": "x"},
        {"verb": "review sources"},
    ],
)
def test_a_document_that_names_nothing_to_show_gives_nothing(project, change):  # noqa: F811
    document = json.loads(printed())
    assert rechecked(json.dumps({**document, **change}), WHERE) is None


def grounded(key):
    text = f"Trust is behavioural [@{key}]."
    comment = {"kind": "rewrite", "quote": COMMENTS[1]["quote"], "text": text}
    document = json.loads(printed())
    return {**document, "comments": [comment], "ground": True}


def test_a_kept_paper_the_section_lacks_is_shown_when_the_payload_says_ground(project):  # noqa: F811
    document = grounded("sample_dt_overview_2024")
    assert len(rechecked(json.dumps(document), WHERE)["comments"]) == 1
    for ground in (False, "true", None):
        assert rechecked(json.dumps({**document, "ground": ground}), WHERE) is None


def test_a_kept_paper_past_what_a_prompt_holds_is_shown_too(project):  # noqa: F811
    evidence = dossier_dir(config.PROJECT_ROOT / SURVEY) / "evidence.md"
    long = f"# Kept evidence\n\n## `sample_dt_overview_2024`\n\nclaim: {'x' * MAX_EVIDENCE}\n"
    evidence.write_text(long, encoding="utf-8")
    document = grounded("sample_dt_overview_2024")
    assert len(rechecked(json.dumps(document), WHERE)["comments"]) == 1


def test_a_forged_ground_shows_no_key_the_dossier_does_not_keep(project):  # noqa: F811
    evidence = dossier_dir(config.PROJECT_ROOT / SURVEY) / "evidence.md"
    kept = evidence.read_text("utf-8").replace("sample_dt_overview_2024", "sample_dt_sync_2023")
    evidence.write_text(kept, encoding="utf-8")
    assert rechecked(json.dumps(grounded("sample_dt_overview_2024")), WHERE) is None
    assert rechecked(json.dumps(grounded("not_in_ledger_2020")), WHERE) is None


def test_a_linked_draft_gives_nothing(project):  # noqa: F811
    document = json.loads(printed())
    linked = config.PROJECT_ROOT / "content/drafts/linked.md"
    linked.symlink_to(config.PROJECT_ROOT / SURVEY)
    document["draft"] = "content/drafts/linked.md"
    assert rechecked(json.dumps(document), WHERE) is None


def test_the_text_form_gives_nothing(project):  # noqa: F811
    assert (
        rechecked(f"Feedback on {SECTION}, {SURVEY}: 1 comments\n\n1. line 3  note", WHERE) is None
    )
    assert rechecked('"review feedback" {', WHERE) is None


def command(subject=f"python -m chitragupta.review feedback {SURVEY} --json", call="c1"):
    return {
        "kind": "command",
        "seq": 0,
        "agent": None,
        "call": call,
        "tool": "t",
        "subject": subject,
    }


def _told(tmp_path, items, run=inline):
    found, adapter, _ = _made(tmp_path, run=run, draft=None)

    async def body():
        await found.start()
        live = found.attach()
        for item in items:
            adapter.queue.put_nowait(item)
        await _drained(adapter)
        await found.close()
        later = found.attach()
        kept, seen = [], []
        while not live._queue.empty():
            seen.append(await live.get())
        while not later._queue.empty():
            kept.append(await later.get())
        return seen, kept

    seen, kept = asyncio.run(body())
    return [[e for e in told if e and e["kind"] == "feedback"] for told in (seen, kept)]


def test_the_page_is_told_once_and_a_page_that_comes_later_is_not(project, tmp_path):  # noqa: F811
    seen, kept = _told(tmp_path, [command(), result(printed())])
    assert [len(event["comments"]) for event in seen] == [2]
    assert kept == []


def test_a_failed_or_other_result_tells_nothing(project, tmp_path):  # noqa: F811
    output = printed()
    cut = output[: len(output) // 2]
    seen, _ = _told(
        tmp_path,
        [
            *(command(), result(output, ok=False)),
            *(command(), result("a listing")),
            *(command(), result(cut)),
            *(command("cat notes.json"), result(output)),
            result(output),
        ],
    )
    assert seen == []


def test_a_check_that_raises_is_logged_and_the_session_goes_on(
    project,  # noqa: F811
    tmp_path,
    caplog,
):
    output = printed()
    calls = []

    async def run(fn, *args):
        calls.append(fn)
        if fn is rechecked and calls.count(fn) == 1:
            raise RuntimeError("no")
        return fn(*args)

    with caplog.at_level(logging.WARNING, logger=_feedback.__name__):
        seen, _ = _told(tmp_path, [command(), result(output)] * 2, run)
    assert len(seen) == 1
    assert "feedback could not be shown (RuntimeError)" in caplog.text


@pytest.mark.parametrize("bound", [True, False], ids=["handed-over", "reads-only"])
def test_an_agent_that_runs_the_command_puts_its_comments_beside_the_draft(
    isolated_config, tmp_path, app_dir, monkeypatch, bound
):
    agent = bound_agent(tmp_path, app_dir, monkeypatch)
    raw = json.dumps({"section": SECTION, "comments": COMMENTS})
    path = tmp_path / "content/dossiers/dt-overview/survey/feedback.json"
    line = f"python -m chitragupta.review feedback {FAILING} --json"
    write = {"tool": "Write", "input": {"file_path": str(path), "content": raw}, "apply": True}
    command = {"tool": "Bash", "input": {"command": line, "description": "d"}, "run": 1}

    async def body():
        async with served(agent) as client, opened(client) as stream:
            await stream.next()
            if bound:
                await choose(client, FAILING)
            await prompt(client, steps(write, {**command, "raw": True}))
            for _ in range(0 if bound else 2):
                card = await stream.kind("approval")
                await answer(client, card["request"], "once")
            told = await stream.kind("feedback")
            return told

    told = asyncio.run(body())
    assert told["draft"] == FAILING
    assert [comment["kind"] for comment in told["comments"]] == ["rewrite", "note"]
    assert told["run"]["harness"] == "claude-code"
    assert not path.exists()
