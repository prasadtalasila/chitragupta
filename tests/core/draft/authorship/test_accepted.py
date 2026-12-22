import json

import pytest

from chitragupta.core.draft import authorship
from chitragupta.core.draft.authorship import _record
from chitragupta.core.draft.authorship._accepted import replays
from chitragupta.core.draft.dossier._rollback import rollback
from chitragupta.core.draft.dossier._versions import take
from tests.core.draft.authorship.helpers import by_author, journal, labelled, make_draft, write

pytestmark = pytest.mark.usefixtures("isolated_config")

RUN = "r0123456789ab"
OLD = "The twin mirrors the asset. It drifts slowly. It ends."
NEW = "The twin mirrors the asset. It lags behind slowly. It ends."


def accepted(quote="It drifts slowly.", text="It lags behind slowly.", ident="aaaa1111", run=RUN):
    return authorship.Accepted(ident, quote, text, run, "claude-code", "s1")


def begun(text=OLD):
    draft = make_draft(text)
    authorship.person_step(draft)
    return draft


def save(draft, after, *taken):
    before = draft.read_bytes()
    with authorship.saved(draft, before, after.encode("utf-8"), taken):
        write(draft, after)


def test_a_replay_gives_the_text_after_each_rewrite():
    first, second = accepted(), accepted("It ends.", "It stops.", "bbbb2222")
    after = NEW.replace("It ends.", "It stops.")
    assert list(replays(OLD, after, [first, second])) == [(first, NEW), (second, after)]


@pytest.mark.parametrize(
    "before,after",
    [
        ("It drifts slowly. It drifts slowly.", "It lags behind slowly. It drifts slowly."),
        ("It was changed.", "It lags behind slowly."),
        (OLD, OLD + " More."),
        ("It lags behind slowly. " + OLD, "It lags behind slowly. " + OLD + " More."),
    ],
    ids=["twice", "gone", "undone", "undone, its words elsewhere"],
)
def test_a_rewrite_that_did_not_land_is_not_replayed(before, after):
    assert list(replays(before, after, [accepted()])) == []


def test_a_rewrite_that_keeps_its_quote_within_it_is_replayed():
    grown = accepted("It drifts slowly.", "It drifts slowly. Always.")
    after = OLD.replace("slowly.", "slowly. Always.")
    assert list(replays(OLD, after, [grown])) == [(grown, after)]


def test_the_rewrites_new_words_are_the_runs_and_its_kept_words_keep_their_author():
    draft = begun()
    save(draft, NEW, accepted())
    authorship.drain(str(draft))
    assert by_author(labelled(draft, [])) == {"person": 9, RUN: 2}
    entry = journal(draft)[-1]
    assert entry["by"] == {
        "agent": RUN,
        "harness": "claude-code",
        "session": "s1",
        "for": "person",
    }
    assert (entry["suggestion"], entry["accepted_by"]) == ("aaaa1111", "person")


def test_words_typed_over_and_beside_a_rewrite_are_the_persons():
    draft = begun()
    save(draft, NEW.replace("lags", "trails") + " Truly.", accepted())
    authorship.drain(str(draft))
    assert by_author(labelled(draft, [])) == {"person": 11, RUN: 1}
    assert [("suggestion" in e) for e in journal(draft)] == [False, True, False]


def test_two_rewrites_in_one_save_are_two_entries():
    draft = begun()
    after = NEW.replace("It ends.", "It stops.")
    save(draft, after, accepted(), accepted("It ends.", "It stops.", "bbbb2222", "r" + "c" * 12))
    authorship.drain(str(draft))
    assert [e.get("suggestion") for e in journal(draft)] == [None, "aaaa1111", "bbbb2222"]
    assert by_author(labelled(draft, [])) == {"person": 8, RUN: 2, "r" + "c" * 12: 1}


def test_an_undone_rewrite_leaves_no_agent_entry():
    draft = begun()
    save(draft, OLD + " More.", accepted())
    authorship.drain(str(draft))
    assert by_author(labelled(draft, [])) == {"person": 11}


@pytest.mark.parametrize(
    "held", [None, "x", [7], [{"id": "a"}], [{**accepted()._asdict(), "run": "ana"}]]
)
def test_a_waiting_save_whose_acceptances_make_no_sense_is_still_recorded(held):
    draft = begun()
    save(draft, NEW, accepted())
    (waiting,) = _record._pending(draft).glob("*.json")
    raw = json.loads(waiting.read_text(encoding="utf-8"))
    if held is None:
        del raw["accepted"]
    else:
        raw["accepted"] = held
    waiting.write_text(json.dumps(raw), encoding="utf-8")
    authorship.drain(str(draft))
    assert by_author(labelled(draft, [])) == {"person": 11}


def test_a_rollback_over_an_accepted_rewrite_gives_the_words_back():
    draft = begun()
    take(draft, trigger="manual", label="before", with_dossier=True)
    save(draft, NEW, accepted())
    authorship.drain(str(draft))
    rollback(draft, "before")
    assert by_author(labelled(draft, [])) == {"person": 10}


def test_a_cut_is_replayed_and_an_undone_cut_is_not():
    cut = accepted("The twin mirrors the asset.", "The twin mirrors")
    assert [text for _, text in replays(OLD, "The twin mirrors It drifts slowly. It ends.", [cut])]
    assert list(replays(OLD, OLD + " More.", [cut])) == []


def test_a_rewrite_whose_words_are_elsewhere_too_is_replayed():
    before = "It lags behind slowly. " + OLD
    assert len(list(replays(before, "It lags behind slowly. " + NEW, [accepted()]))) == 1
