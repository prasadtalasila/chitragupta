import pytest

from chitragupta.core.draft.authorship import (
    AUTHORSHIP_DIR,
    Run,
    journal_files,
    labelled,
    person_step,
    planned,
    saved,
    start,
)
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import MANUAL, list_versions
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused
from chitragupta.webapp._routes import _authored, declare_authored
from tests.core.draft.authorship.helpers import by_author, tree
from tests.webapp.authored import SURVEY, confirm, confirmed

PATH = "/api/draft/dossier/declare-author"
TITLE = "Declare the author?"
KEPT = "Text recorded as somebody else's is not changed."
NO_WORD = "No word of the present text changes author."
RUN = Run("codex", "s1")
OPEN = "An agent run is open: what it has written so far is included."


@pytest.fixture
def draft(project):
    path = project / SURVEY
    path.write_text("one two three\n", encoding="utf-8")
    return path


def _route():
    (route,) = declare_authored.ROUTES
    return route


def _arguments(**body):
    route = _route()
    return route.arguments(route.body(draft=SURVEY, **body))


def _asked(**body):
    return _authored.confirming(_route(), _arguments(**body))


def _snapshot(draft, text, label):
    draft.write_text(text, encoding="utf-8")
    return take(draft, trigger=MANUAL, label=label, with_dossier=True, records=False).path.name


def _authorship(draft):
    return dossier_dir(draft) / AUTHORSHIP_DIR


def test_the_confirmation_counts_the_units_and_writes_nothing(project, draft):
    before = tree(project)
    asked = _asked(author="agents")
    assert asked["title"] == TITLE
    assert asked["text"] == (f"This records agents as the author of 3 units of `{SURVEY}`. {KEPT}")
    assert asked["details"] == []
    assert asked["snapshot"] is False
    assert tree(project) == before


def test_the_confirmation_names_the_person_and_the_snapshot(draft):
    first = _snapshot(draft, "one\n", "sent")
    _snapshot(draft, "one two three\n", "back")
    assert _asked(author="ben", at="1")["text"] == (
        f"This records ben as the author of 1 unit of `{SURVEY}`, up to snapshot {first}. {KEPT}"
    )


def test_the_confirmation_says_when_no_present_word_changes_author(draft):
    _snapshot(draft, "alpha\n", "a")
    second = _snapshot(draft, "beta\n", "b")
    _snapshot(draft, "gamma\n", "c")
    assert _asked(author="agents", at="1")["text"].endswith(
        f" 1 step of `{SURVEY}`, up to snapshot 001-a. {NO_WORD}"
    )
    assert _asked(author="agents", at="b")["text"] == (
        f"This records agents as the author of 2 steps of `{SURVEY}`, "
        f"up to snapshot {second}. {NO_WORD}"
    )


def test_a_confirmed_declaration_is_written_with_no_snapshot_and_no_gate(client, draft):
    held = draft.read_bytes()
    answer = confirmed(client, PATH, {"draft": SURVEY, "author": "agents"})
    assert answer.status_code == 200, answer.text
    found = answer.json()
    assert (found["snapshot"], found["gate"]) == (None, None)
    told = {name: found["payload"][name] for name in ("author", "units", "steps", "snapshot")}
    assert told == {"author": "agents", "units": 3, "steps": 1, "snapshot": None}
    assert by_author(labelled(draft, [])) == {"declared": 3}
    assert draft.read_bytes() == held
    assert list_versions(draft) == []


def test_the_confirmation_and_the_write_leave_the_core_thread(client, draft, monkeypatch):
    spares, ran = client.app.app.state.spares, []
    run = spares.run
    monkeypatch.setattr(spares, "run", lambda fn, kw: ran.append(fn.__name__) or run(fn, kw))
    assert confirmed(client, PATH, {"draft": SURVEY, "author": "ben"}).status_code == 200
    assert ran == ["asked", "performed"]


def _a_run_that_changed_the_draft(draft):
    person_step(draft)
    start(draft, RUN)
    draft.write_text("one two three four\n", encoding="utf-8")


def _a_change_nobody_recorded(draft):
    person_step(draft)
    draft.write_text("one two three four\n", encoding="utf-8")


def _declared_already(draft):
    route = _route()
    route.builder(**_arguments(author="agents"))


REFUSED = (
    (
        _a_run_that_changed_the_draft,
        f"An agent run is open for `{SURVEY}`. Declare once it has ended, "
        "or take a snapshot to end it.",
    ),
    (
        _a_change_nobody_recorded,
        f"`{SURVEY}` holds a change nothing has recorded. Take a snapshot to record it as "
        "yours, or declare its author with `--unrecorded`; then run this again.",
    ),
    (
        _declared_already,
        f"`{SURVEY}` already names `agents` as the author there; nothing was declared.",
    ),
)


@pytest.mark.parametrize(
    "before, message", REFUSED, ids=lambda value: getattr(value, "__name__", "")
)
def test_what_the_core_refuses_is_said_word_for_word(project, draft, before, message):
    before(draft)
    held = tree(project)
    with pytest.raises(Conflict) as refused:
        _asked(author="agents")
    assert str(refused.value) == message
    assert tree(project) == held


def test_a_refusal_answers_the_confirmation(client, draft):
    _a_change_nobody_recorded(draft)
    answer = confirm(client, PATH, {"draft": SURVEY, "author": "agents"})
    assert answer.status_code == 409
    assert answer.json()["refusal"]["message"] == REFUSED[1][1]


def test_a_bad_id_two_flags_and_no_dossier_are_refused(project, draft):
    with pytest.raises(UsageRefused, match="not 'Not an id'"):
        _asked(author="Not an id")
    with pytest.raises(UsageRefused, match="cannot be used together"):
        _asked(author="ben", at="1", unrecorded=True)
    fresh = project / "content/drafts/fresh.md"
    fresh.write_text("one\n", encoding="utf-8")
    route = _route()
    body = route.body(draft="content/drafts/fresh.md", author="ben")
    with pytest.raises(NotFound, match="has no dossier"):
        _authored.confirming(route, route.arguments(body))


def test_an_unrecorded_change_says_when_an_agent_run_is_open(draft):
    _a_change_nobody_recorded(draft)
    asked = _asked(author="ben", unrecorded=True)
    assert asked["text"] == f"This records ben as the author of 1 unit of `{SURVEY}`. {KEPT}"
    assert asked["details"] == []
    start(draft, RUN)
    draft.write_text("one two three four five six\n", encoding="utf-8")
    asked = _asked(author="ben", unrecorded=True)
    assert "2 units" in asked["text"]
    assert asked["details"] == [OPEN]


def test_an_open_run_is_not_said_of_earlier_text(draft):
    person_step(draft)
    start(draft, RUN)
    assert _asked(author="agents")["details"] == []


def test_a_change_while_the_confirmation_is_worked_out_refuses_the_write(draft, monkeypatch):
    def changed_after(path, claim):
        told = planned(path, claim)
        draft.write_text("one two three four five six seven\n", encoding="utf-8")
        return told

    monkeypatch.setattr(declare_authored, "planned", changed_after)
    arguments = _arguments(author="agents")
    said = _authored.confirming(_route(), arguments)
    assert "3 units" in said["text"]
    with pytest.raises(Conflict) as refused:
        _authored.perform(_route(), arguments, said["expect"])
    assert str(refused.value) == _authored.CHANGED
    assert journal_files(draft) == []


def _edited(draft):
    draft.write_text("one two\n", encoding="utf-8")


def _journal_grew(draft):
    journal_files(draft)[0].write_bytes(journal_files(draft)[0].read_bytes() + b"\n")


def _a_co_authors_journal(draft):
    (_authorship(draft) / "journal" / "ben.jsonl").write_bytes(b"")


def _a_run_opened(draft):
    (_authorship(draft) / "open.json").write_text("{}", encoding="utf-8")


def _a_save(draft):
    with saved(draft, draft.read_bytes(), b"one two three four\n"):
        pass


def _the_snapshot_changed(draft):
    list_versions(draft)[0].source.write_text("changed\n", encoding="utf-8")


CHANGES = (
    _edited,
    _journal_grew,
    _a_co_authors_journal,
    _a_run_opened,
    _a_save,
    _the_snapshot_changed,
)


@pytest.mark.parametrize("change", CHANGES, ids=lambda change: change.__name__)
def test_a_change_after_the_dialog_opened_refuses_the_write(project, draft, change):
    _snapshot(draft, "one\n", "sent")
    _snapshot(draft, "one two three\n", "back")
    person_step(draft)
    arguments = _arguments(author="ben", at="1")
    expect = _authored.confirming(_route(), arguments)["expect"]
    assert _authored.confirming(_route(), arguments)["expect"] == expect
    change(draft)
    before = tree(project)
    with pytest.raises(Conflict) as refused:
        _authored.perform(_route(), arguments, expect)
    assert str(refused.value) == _authored.CHANGED
    assert tree(project) == before
