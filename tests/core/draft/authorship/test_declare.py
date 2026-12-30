import json

import pytest

from chitragupta.core import _file_lock, config, events
from chitragupta.core.journal import _steps
from chitragupta.core.draft.authorship import (
    Accepted,
    Claim,
    Declared,
    Run,
    _declare,
    _files,
    _store,
    declare,
    finish,
    labelled,
    person_step,
    planned,
    saved,
    start,
)
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._declare_author import build_dossier_declare_author
from chitragupta.core.draft.dossier._rollback import rollback
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import MANUAL, VersionError
from chitragupta.core.draft.spec import digest
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused
from tests.core.draft.authorship.helpers import (
    TEN,
    add_lines,
    apart,
    by_author,
    journal,
    make_draft,
    old_checkpoint,
    tree,
    write,
)

AGENTS = Claim("agents")
BEN = Claim("ben", unrecorded=True)
FOUR = "one two three four\n"
FOURTEEN = "a1 a2 a3 a4 a5 a6 a7 a8 a9 a10 a11 a12 a13 a14"
ELEVEN = "b1 b2 b3 b4 b5 b6 b7 b8 b9 b10 b11"
NAME = "content/drafts/book/ch.md"
SESSION = Run("codex", "s1")
SKILL = Run("codex", "s1", skill="draft-reviser")


@pytest.fixture(autouse=True)
def ana(isolated_config, monkeypatch):
    monkeypatch.setattr(config, "AUTHOR_ID", "ana")
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)


def _snapshot(draft, text, label, records=False):
    write(draft, text)
    return take(draft, trigger=MANUAL, label=label, with_dossier=True, records=records)


def _authors(draft):
    return by_author(labelled(draft, []))


def _recorded(text=FOUR):
    draft = make_draft(text)
    person_step(draft)
    return draft


def _changed():
    draft = _recorded()
    write(draft, "one two three four five\n")
    return draft


def _with_a_run():
    draft = _recorded(f"{FOURTEEN}\n")
    start(draft, SESSION)
    write(draft, f"{FOURTEEN} {ELEVEN}\n")
    finish(draft, SKILL)
    return draft


def _save(draft, before, after):
    with saved(draft, before.encode(), after.encode()):
        write(draft, after)


def _apart_and_open():
    draft = _recorded()
    apart(draft, ("ben", f"ben {FOUR}"), ("cara", f"cara {FOUR}"))
    write(draft, f"cara {FOUR}")
    _store.write_open(draft, {"id": "r1", "harness": "codex", "session": "s1", "turn": None})
    return draft


def test_an_old_draft_never_recorded():
    draft = make_draft()
    _snapshot(draft, FOUR, "a")
    write(draft, f"{TEN}\n")

    assert declare(draft, AGENTS) == Declared(units=10, steps=2, snapshot=None)
    *guessed, last = journal(draft, "ana")
    assert [entry["inferred"] for entry in guessed] == [True, True]
    assert last["kind"] == "declare"
    assert last["by"] == {"agent": "declared", "for": "ana"}
    assert last["declared_by"] == "ana"
    assert last["covers"] == [entry["id"] for entry in guessed]
    assert last["from"] == last["to"] == guessed[-1]["to"]
    assert _authors(draft) == {"declared": 10}


def test_an_old_draft_already_recorded():
    draft = _recorded()
    path = _files.journal_path(draft)
    before = path.read_bytes()

    assert declare(draft, Claim("ben")) == Declared(units=4, steps=1, snapshot=None)
    after = path.read_bytes()
    assert after.startswith(before)
    assert len(after[len(before) :].splitlines()) == 1
    assert journal(draft, "ana")[-1]["by"] == {"person": "ben"}
    assert _authors(draft) == {"declared:ben": 4}
    assert _store.cached(draft, _store.load(draft))


def test_a_baseline_after_the_advised_snapshot():
    draft = _changed()
    take(draft, trigger=MANUAL, label="mine", with_dossier=True)

    assert declare(draft, AGENTS) == Declared(units=4, steps=1, snapshot=None)
    assert _authors(draft) == {"declared": 4, "ana": 1}


def test_a_baseline_after_the_advised_unrecorded_step():
    draft = _changed()
    declare(draft, BEN)

    assert declare(draft, AGENTS) == Declared(units=4, steps=1, snapshot=None)
    assert _authors(draft) == {"declared": 4, "declared:ben": 1}


def test_a_declaration_that_changes_only_an_older_text():
    draft = make_draft()
    _snapshot(draft, FOUR, "a")
    _snapshot(draft, "five six seven\n", "b")
    person_step(draft)

    assert declare(draft, Claim("ben", at="001")) == Declared(0, 1, "001-a")
    rollback(draft, "001")
    assert _authors(draft) == {"declared:ben": 4}


@pytest.mark.parametrize("act", [planned, declare])
def test_only_a_declaration_says_the_history_is_worked_out_once(act, monkeypatch):
    draft = make_draft()
    for at in range(10):
        _snapshot(draft, f"text {at}\n", f"s{at}")
    notes = []
    monkeypatch.setattr(events, "note", notes.append)
    act(draft, AGENTS)

    assert ["This happens once." in note for note in notes] == ([True] if act is declare else [])


def test_a_change_while_the_history_is_worked_out_refuses_the_declaration(monkeypatch):
    draft = make_draft(FOUR)
    locked = _declare.locked

    def changed_first(path):
        write(draft, "one two three four five six\n")
        return locked(path)

    monkeypatch.setattr(_declare, "locked", changed_first)
    with pytest.raises(Conflict) as refused:
        declare(draft, AGENTS)
    assert str(refused.value) == (
        f"`{NAME}` changed while its history was worked out; nothing was declared. Run this again."
    )
    assert _files.journal_files(draft) == []


def test_at_leaves_later_text():
    draft = make_draft()
    for label, text in {"a": "one\n", "b": "one two\n", "c": FOUR}.items():
        _snapshot(draft, text, label)
    write(draft, f"{TEN}\n")

    assert declare(draft, Claim("agents", at="3")) == Declared(4, 3, "003-c")
    assert _authors(draft) == {"declared": 4, "person": 6}


def test_at_covers_a_text_between_two_equal_snapshots():
    draft = make_draft()
    for label, text in {"a": FOUR, "b": "five six seven\n", "c": FOUR}.items():
        _snapshot(draft, text, label)
    person_step(draft)
    declare(draft, Claim("agents", at="003"))
    rollback(draft, "002")

    assert _authors(draft) == {"declared": 3}


def test_at_ignores_a_later_rollback_to_the_same_text():
    draft = make_draft()
    _snapshot(draft, FOUR, "a")
    _snapshot(draft, "five six seven\n", "b")
    person_step(draft)
    rollback(draft, "001")

    assert declare(draft, Claim("agents", at="001")) == Declared(4, 1, "001-a")
    rollback(draft, "002")
    assert _authors(draft) == {"person": 3}


@pytest.mark.parametrize("raw", [None, b"\xff"])
def test_at_skips_an_earlier_snapshot_it_cannot_read(raw):
    draft = make_draft()
    first = _snapshot(draft, "zero\n", "a")
    _snapshot(draft, FOUR, "b")
    if raw is None:
        first.source.unlink()
    else:
        first.source.write_bytes(raw)

    assert declare(draft, Claim("agents", at="b")).units == 4


def test_at_skips_an_earlier_snapshot_the_journal_never_held():
    draft = _recorded()
    _snapshot(draft, "zero\n", "a")
    _snapshot(draft, FOUR, "b")

    assert declare(draft, Claim("agents", at="b")).units == 4


def test_unrecorded_takes_only_the_change():
    draft = _with_a_run()
    before = _authors(draft)
    write(draft, f"{FOURTEEN} {ELEVEN} pasted\n")

    assert declare(draft, BEN) == Declared(units=1, steps=1, snapshot=None)
    last = journal(draft, "ana")[-1]
    assert (last["kind"], last["by"], last["declared_by"]) == ("edit", {"person": "ben"}, "ana")
    assert sorted(before.values()) == [11, 14]
    assert _authors(draft) == before | {"declared:ben": 1}


def test_unrecorded_on_a_draft_never_recorded():
    draft = make_draft()
    _snapshot(draft, FOUR, "a")
    write(draft, "one two three four five six\n")

    assert declare(draft, BEN).units == 2
    assert _authors(draft) == {"person": 4, "declared:ben": 2}


def test_unrecorded_leaves_an_open_run_open():
    draft = _recorded()
    start(draft, SESSION)
    write(draft, "one two three four five\n")
    declare(draft, BEN)

    assert labelled(draft, []).run_open
    assert _authors(draft) == {"person": 4, "declared:ben": 1}


def test_unrecorded_again_corrects_the_author():
    draft = _recorded()
    write(draft, "one two three four five\n")
    declare(draft, BEN)
    again = declare(draft, Claim("cara", unrecorded=True))

    assert again == Declared(units=1, steps=1, snapshot=None)
    step, last = journal(draft, "ana")[-2:]
    assert last["covers"] == [step["id"]]
    assert _authors(draft) == {"person": 4, "declared:cara": 1}
    declare(draft, Claim("agents", unrecorded=True))
    assert _authors(draft) == {"person": 4, "declared": 1}


def test_unrecorded_again_joins_heads_that_agree():
    draft = _recorded()
    write(draft, "one two three four five\n")
    declare(draft, BEN)
    apart(draft, ("ben", FOUR), ("cara", FOUR), record=lambda one: declare(one, BEN))
    write(draft, FOUR)
    declare(draft, Claim("agents", unrecorded=True))

    merge, last = _store.load(draft).entries[-2:]
    assert (merge["kind"], merge["by"]) == ("merge", {"person": "ana"})
    assert last["prev"] == [merge["id"]]
    assert (_files.folder(draft) / "head.md").read_text(encoding="utf-8") == FOUR


def test_a_baseline_leaves_an_unrecorded_step():
    draft = _recorded()
    write(draft, "one two three four five\n")
    declare(draft, BEN)
    declare(draft, AGENTS)

    assert _authors(draft) == {"declared": 4, "declared:ben": 1}


def test_a_baseline_again_corrects_the_author():
    draft = _recorded()
    declare(draft, AGENTS)

    assert declare(draft, Claim("ben")) == Declared(units=4, steps=1, snapshot=None)
    assert _authors(draft) == {"declared:ben": 4}


def test_a_waiting_save_is_recorded_first():
    draft = make_draft(FOUR)
    _save(draft, FOUR, "one two three four five\n")
    declare(draft, AGENTS)

    assert _authors(draft) == {"declared": 4, "ana": 1}
    assert list((_files.folder(draft) / "pending").iterdir()) == []


def test_a_waiting_save_is_no_change_by_an_open_run():
    draft = _recorded()
    start(draft, SESSION)
    _save(draft, FOUR, "one two three four five\n")
    declare(draft, AGENTS)

    assert _authors(draft) == {"declared": 4, "ana": 1}
    assert labelled(draft, []).run_open


@pytest.mark.parametrize("claim", [AGENTS, Claim("agents", at="a"), BEN])
def test_planned_writes_nothing(claim):
    draft = make_draft()
    _snapshot(draft, FOUR, "a")
    write(draft, f"{TEN}\n")
    before = tree(config.CONTENT_DIR)
    told = planned(draft, claim)

    assert tree(config.CONTENT_DIR) == before
    assert not _files.folder(draft).exists()
    assert declare(draft, claim) == told


def test_a_draft_with_two_heads():
    draft = _recorded()
    merged = f"both {FOUR}"
    apart(draft, ("ben", merged), ("cara", merged))
    write(draft, merged)
    held = len(_store.load(draft).entries)
    declare(draft, AGENTS)

    merge, last = _store.load(draft).entries[held:]
    assert (merge["kind"], merge["by"]) == ("merge", {"person": "ana"})
    assert (last["kind"], last["prev"]) == ("declare", [merge["id"]])
    assert by_author(labelled(draft, []))["declared"] == 4


def test_a_worked_out_word_a_merge_brought_in_is_covered():
    draft = _recorded()
    state = _store.load(draft)
    text = "one two three four five six x\n"
    write(draft, text)
    ops = [["k", 4], ["c", "five six", [["person", 1, True], ["cara", 1]]]]
    ops.append(["cu", "code", "x = 1", ["person", 1, True]])
    entry = _store.opened(state, digest(text), "merge") | {"by": {"person": "ana"}, "removed": {}}
    add_lines(draft, "ana", [entry | {"ops": ops}])

    declare(draft, AGENTS)
    assert entry["id"] in journal(draft, "ana")[-1]["covers"]
    assert _authors(draft) == {"declared": 6, "cara": 1}


def test_heads_apart_with_a_run_open_and_the_text_of_one_of_them():
    draft = _apart_and_open()
    declare(draft, AGENTS)

    assert _authors(draft) == {"declared": 4, "cara": 1}


def test_the_payload():
    draft = make_draft()
    _snapshot(draft, FOUR, "a")
    found = build_dossier_declare_author(str(draft), "agents", at="1")

    told = {key: found[key] for key in ("draft", "author", "snapshot", "units", "steps", "notes")}
    assert told == {
        "draft": NAME,
        "author": "agents",
        "snapshot": "001-a",
        "units": 4,
        "steps": 1,
        "notes": [],
    }
    assert "dossier declare-author" in found["command"]
    assert "--author agents --at 1" in found["command"]


def test_an_accepted_suggestion_stays_its_runs_beside_declared_text():
    draft = _recorded()
    after = "one two 3 three four five\n"
    accepted = [Accepted("E1", "two three", "two 3 three", "r0123456789ab", "codex", "s1")]
    with saved(draft, draft.read_bytes(), after.encode("utf-8"), accepted):
        write(draft, after)

    assert declare(draft, AGENTS) == Declared(4, 1, None)
    assert _authors(draft) == {"declared": 4, "r0123456789ab": 1, "ana": 1}
    [suggested] = [entry for entry in journal(draft, "ana") if "suggestion" in entry]
    assert (suggested["suggestion"], suggested["accepted_by"]) == ("E1", "ana")


def _no_draft():
    draft = make_draft(FOUR)
    draft.unlink()
    return draft


def _no_dossier():
    draft = make_draft(FOUR)
    (dossier_dir(draft) / "scope.md").unlink()
    dossier_dir(draft).rmdir()
    return draft


def _all_observed():
    draft = make_draft()
    start(draft, SESSION)
    write(draft, FOUR)
    finish(draft, SKILL)
    return draft


def _all_a_snapshot_runs():
    draft = make_draft()
    old_checkpoint(draft, "start")
    write(draft, FOUR)
    old_checkpoint(draft, "end", skill="survey-writer")
    return draft


def _never_recorded_and_unchanged():
    draft = make_draft()
    _snapshot(draft, FOUR, "a")
    return draft


def _a_waiting_save_only():
    draft = _recorded()
    _save(draft, FOUR, "one two three four five\n")
    return draft


def _unknown_snapshot():
    draft = _recorded()
    _snapshot(draft, "zero\n", "odd")
    write(draft, FOUR)
    return draft


def _unreadable_snapshot():
    draft = make_draft()
    _snapshot(draft, FOUR, "odd").source.unlink()
    return draft


def _run_open():
    draft = _recorded()
    start(draft, SESSION)
    write(draft, "one two three four five\n")
    return draft


def _changed_with_a_snapshot():
    draft = make_draft()
    _snapshot(draft, FOUR, "a")
    person_step(draft)
    write(draft, "one two three four five\n")
    return draft


def _changed_after_a_first_save():
    draft = make_draft(FOUR)
    _save(draft, FOUR, "one two three four five\n")
    write(draft, "one two three four five six\n")
    return draft


def _declared_already():
    draft = _recorded()
    declare(draft, AGENTS)
    return draft


def _corrected_already():
    draft = _changed()
    declare(draft, BEN)
    declare(draft, Claim("cara", unrecorded=True))
    return draft


def _declared_unrecorded():
    draft = _changed()
    declare(draft, BEN)
    return draft


def _cloned():
    draft = _all_observed()
    (_files.folder(draft) / ".lock").unlink()
    return draft


def _carry_unfinished():
    draft = _recorded()
    folder = _steps.journal_dir()
    folder.mkdir(parents=True)
    named = _steps._relative(_files.journal_path(draft))
    body = json.dumps({"steps": [{"path": named}]})
    (folder / "t1.committed.json").write_text(body, encoding="utf-8")
    return draft


RECORDED = f"Every word of `{NAME}` in question has a recorded author; nothing was declared."
UNCHANGED = f"`{NAME}` holds no unrecorded change; nothing was declared."
OPEN = (
    f"An agent run is open for `{NAME}`. Declare once it has ended, or take a snapshot to end it."
)
PENDING = (
    f"`{NAME}` holds a change nothing has recorded. Take a snapshot to record it as yours, or "
    "declare its author with `--unrecorded`; then run this again."
)


def _already(author):
    return f"`{NAME}` already names `{author}` as the author there; nothing was declared."


CARA = Claim("cara", unrecorded=True)
REFUSED = {
    "a change unrecorded": (_changed, AGENTS, Conflict, PENDING),
    "a change unrecorded, at": (_changed_with_a_snapshot, Claim("ben", "1"), Conflict, PENDING),
    "a change after a save": (_changed_after_a_first_save, AGENTS, Conflict, PENDING),
    "a baseline repeated": (_declared_already, AGENTS, Conflict, _already("agents")),
    "a step repeated": (_declared_unrecorded, BEN, Conflict, _already("ben")),
    "a correction repeated": (_corrected_already, CARA, Conflict, _already("cara")),
    "no draft": (_no_draft, AGENTS, NotFound, f"No such draft: {NAME}"),
    "no dossier": (_no_dossier, AGENTS, NotFound, "has no dossier"),
    "a bad id": (_recorded, Claim("Bad!"), UsageRefused, "lowercase letters, digits and hyphens"),
    "a reserved id": (_recorded, Claim("declared"), UsageRefused, "not a reserved name"),
    "both flags": (_recorded, Claim("ben", "1", True), UsageRefused, "cannot be used together"),
    "all observed": (_all_observed, AGENTS, Conflict, RECORDED),
    "a copy with no lock": (_cloned, AGENTS, Conflict, RECORDED),
    "a run the snapshots show": (_all_a_snapshot_runs, AGENTS, Conflict, RECORDED),
    "nothing unrecorded": (_all_observed, BEN, Conflict, UNCHANGED),
    "never recorded, unchanged": (_never_recorded_and_unchanged, BEN, Conflict, UNCHANGED),
    "a waiting save": (_a_waiting_save_only, BEN, Conflict, UNCHANGED),
    "heads apart": (_apart_and_open, BEN, Conflict, UNCHANGED),
    "a snapshot unknown": (_unknown_snapshot, Claim("ben", "1"), Conflict, "snapshot `001-odd`"),
    "no copy": (_unreadable_snapshot, Claim("ben", "1"), Conflict, "snapshot `001-odd`"),
    "no such snapshot": (_unknown_snapshot, Claim("ben", "9"), VersionError, "has no version '9'"),
    "a run open": (_run_open, AGENTS, Conflict, OPEN),
    "a carry unfinished": (_carry_unfinished, AGENTS, Conflict, "Nothing was written."),
}


@pytest.mark.parametrize("act", [planned, declare])
@pytest.mark.parametrize("case", REFUSED)
def test_a_refusal_changes_no_file(case, act):
    made, claim, kind, message = REFUSED[case]
    draft = made()
    before = tree(config.CONTENT_DIR)
    with pytest.raises(kind) as refused:
        act(draft, claim)

    assert message in str(refused.value)
    assert tree(config.CONTENT_DIR) == before


def test_an_empty_draft_never_recorded_has_nothing_unrecorded():
    draft = make_draft()
    write(draft, "")
    with pytest.raises(Conflict, match="holds no unrecorded change"):
        declare(draft, BEN)
    assert not _files.folder(draft).exists()


def test_another_command_holds_the_lock(monkeypatch):
    draft = _recorded()
    monkeypatch.setattr(_files, "WAIT_SECONDS", 0)
    before = tree(config.CONTENT_DIR)
    with _file_lock.held(_files.folder(draft) / ".lock"), pytest.raises(Conflict) as refused:
        declare(draft, AGENTS)

    assert str(refused.value) == f"Another command is recording `{NAME}`; try again."
    assert tree(config.CONTENT_DIR) == before


def test_a_failure_to_write_is_raised(monkeypatch):
    draft = _recorded()

    def full(*_args):
        raise OSError("disk full")

    with monkeypatch.context() as patched:
        patched.setattr(_store, "write_atomically", full)
        with pytest.raises(OSError, match="disk full"):
            declare(draft, AGENTS)

    assert _authors(draft) == {"declared": 4}
    with pytest.raises(Conflict, match="already names `agents`"):
        declare(draft, AGENTS)
    declare(draft, Claim("ben"))
    assert _authors(draft) == {"declared:ben": 4}
    assert _store.cached(draft, _store.load(draft))
