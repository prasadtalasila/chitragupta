from collections import Counter

import pytest

from chitragupta.core.draft.authorship import (
    Run,
    _files,
    _store,
    drain,
    finish,
    labelled,
    person_step,
    saved,
    start,
)
from chitragupta.core.draft.authorship._carry import Carried, carrying
from chitragupta.core.draft.authorship._declared import credited, is_declared, overlaid, plain
from chitragupta.core.draft.authorship._files import JournalRefused
from chitragupta.core.draft.authorship._labels import inferred, replayed
from chitragupta.core.draft.dossier._rollback import rollback
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import MANUAL
from chitragupta.core.draft.spec import digest
from tests.core.draft.authorship.helpers import (
    PERSON,
    TEN,
    add_lines,
    agent,
    by_author,
    journal,
    make_draft,
    old_checkpoint,
    write,
    writing_as,
)

AGENTS = {"agent": "declared", "for": "ana"}
BEN = {"person": "ben"}
FOUR = "one two three four\n"
RUN = Run("codex", "s1", skill="draft-reviser")


def _line(name, prev, texts, **told):
    before, after = (digest(text) for text in texts)
    at = f"2026-12-22T0{name[1]}:00:00Z"
    entry = {"v": 1, "id": name, "prev": prev, "kind": "edit", "at": at, "from": before}
    return entry | {"to": after, "by": PERSON, "removed": {}} | told


def _claim(name, prev, text, covers, by):
    entry = _line(name, prev, (text, text), kind="declare", by=by, declared_by="ana")
    del entry["removed"]
    return entry | {"covers": covers}


def _guess(text=FOUR):
    return _line("e1", [], ("", text), ops=[["i", text.strip()]], inferred=True)


def _declared(draft, by=AGENTS, name="ana"):
    entries = _store.load(draft).entries
    covers = [entry["id"] for entry in entries if entry.get("inferred")]
    text = draft.read_text(encoding="utf-8")
    add_lines(draft, name, [_claim("d9", [entries[-1]["id"]], text, covers, by)])


def _old_draft():
    draft = make_draft(FOUR)
    person_step(draft)
    return draft


def _balanced(labels):
    removed = Counter()
    for (_, whose), count in labels.removed.items():
        removed[whose] += count
    kept = Counter(labels.authors)
    return all(kept[who] == n - removed[who] for who, n in labels.written.items())


def test_a_covered_entry_is_the_declared_authors(isolated_config):
    draft = _old_draft()
    before = _store.load(draft).entries
    _declared(draft)

    found = labelled(draft, [])
    assert by_author(found) == {"declared": 4}
    assert found.labels.written == {"declared": 4}
    assert found.labels.agents == {"declared": {"for": "ana"}}
    assert not found.unrecorded
    state = _store.load(draft)
    assert state.entries[:-1] == before
    assert inferred(state.entries) == [True] * 4


def test_a_rollback_to_a_covered_text_keeps_the_declared_author(isolated_config):
    draft = make_draft(f"{TEN}\n")
    take(draft, trigger=MANUAL, label="old", with_dossier=True, records=False)
    write(draft, FOUR)
    person_step(draft)
    _declared(draft)
    write(draft, "five six\n")
    person_step(draft)
    rollback(draft, "001")

    assert journal(draft)[-1]["kind"] == "restore"
    found = labelled(draft, [])
    assert by_author(found) == {"declared": 10}
    (_files.folder(draft) / "labels.json").unlink()
    assert labelled(draft, []).labels == found.labels


def test_a_worked_out_return_to_an_older_text_is_covered(isolated_config):
    draft = make_draft()
    for label, text in {"a": FOUR, "b": "one two\n", "c": FOUR}.items():
        write(draft, text)
        take(draft, trigger=MANUAL, label=label, with_dossier=True, records=False)
    person_step(draft)
    _declared(draft)

    entries = _store.load(draft).entries
    assert [entry["kind"] for entry in entries] == ["edit", "edit", "restore", "declare"]
    assert by_author(labelled(draft, [])) == {"declared": 4}


def test_a_rollback_to_the_text_it_was_declared_at(isolated_config):
    draft = _old_draft()
    _declared(draft)
    write(draft, "five six\n")
    person_step(draft)
    write(draft, FOUR)
    person_step(draft)

    assert journal(draft)[-1]["labels_of"] == "d9"
    assert by_author(labelled(draft, [])) == {"declared": 4}


def test_observed_steps_keep_their_author(isolated_config):
    draft = _old_draft()
    start(draft, RUN)
    write(draft, "one two three four by a run\n")
    finish(draft, RUN)
    before = draft.read_bytes()
    after = b"one two three four by a run then me\n"
    with writing_as("cara"):
        with saved(draft, before, after):
            draft.write_bytes(after)
        drain(str(draft))
    entries = _store.load(draft).entries
    [run] = _store.load(draft).labels.agents
    covers = [entry["id"] for entry in entries]
    add_lines(draft, "ana", [_claim("d9", covers[-1:], after.decode(), covers, AGENTS)])

    assert by_author(labelled(draft, [])) == {"declared": 4, run: 3, "cara": 2}


def test_a_run_the_snapshots_show_is_left_alone(isolated_config):
    draft = make_draft("one two\n")
    old_checkpoint(draft, "start")
    write(draft, FOUR)
    old_checkpoint(draft, "end", skill="survey-writer")
    person_step(draft)
    _declared(draft, BEN)

    assert by_author(labelled(draft, [])) == {"declared:ben": 2, "snapshot-002": 2}


def test_a_declared_person_is_told_apart(isolated_config):
    draft = _old_draft()
    _declared(draft, BEN)

    found = labelled(draft, [])
    assert by_author(found) == {"declared:ben": 4}
    assert found.labels.agents == {}
    assert is_declared("declared:ben") and is_declared("declared") and not is_declared("ben")
    assert (plain("declared:ben"), plain("ben")) == ("ben", "ben")


def test_the_latest_declaration_wins(isolated_config):
    draft = make_draft(FOUR)
    first = _claim("d2", ["e1"], FOUR, ["e1"], AGENTS)
    second = _claim("d3", ["d2"], FOUR, ["e1"], BEN)
    add_lines(draft, "ana", [_guess(), first, second])

    assert by_author(labelled(draft, [])) == {"declared:ben": 4}


def test_two_machines_read_one_answer(isolated_config):
    ours = [_guess(), _claim("d2", ["e1"], FOUR, ["e1"], AGENTS)]
    theirs = [_guess(), _claim("d3", ["e1"], FOUR, ["e1"], BEN)]
    found = []
    for name, (ana, ben) in {"a.md": (ours, theirs), "b.md": (theirs, ours)}.items():
        draft = make_draft(FOUR, name)
        add_lines(draft, "ana", ana)
        add_lines(draft, "ben", ben)
        found.append(labelled(draft, []).labels)

    assert found[0] == found[1]
    assert found[0].authors == ["declared:ben"] * 4


def test_a_declaration_and_a_step_made_apart(isolated_config):
    draft = make_draft("one two three four five\n")
    guess = _guess()
    claim = _claim("d3", ["e1"], FOUR, ["e1"], AGENTS)
    texts = (FOUR, "one two three four five\n")
    step = _line("e2", ["e1"], texts, by=BEN, ops=[["k", 4], ["i", "five"]])
    add_lines(draft, "ana", [guess, claim])
    add_lines(draft, "ben", [step])
    assert by_author(labelled(draft, [])) == {"declared": 4, "ben": 1}
    with writing_as("cara"):
        person_step(draft)

    [merge] = journal(draft, "cara")
    assert merge["prev"] == ["e2", "d3"]
    assert by_author(labelled(draft, [])) == {"declared": 4, "ben": 1}


def test_a_declaration_after_another_line_of_work_keeps_its_own_text(isolated_config):
    guess = _guess()
    longer = "one two three four five\n"
    step = _line("e2", ["e1"], (FOUR, longer), by=BEN, ops=[["k", 4], ["i", "five"]])
    claim = _claim("d3", ["e1"], FOUR, ["e1"], AGENTS)

    assert replayed([guess, step, claim])[0].authors == ["declared"] * 4


def _carried_line(runs, text=FOUR, **told):
    ops = [["c", text.strip(), runs]]
    return _line("e1", [], ("", text), by={"person": "ana"}, ops=ops, **told)


@pytest.mark.parametrize(
    ("run", "after"),
    [
        (["person", 2, True], "declared"),
        (["ana", 2], "ana"),
        (["declared:ben", 2, True], "declared:ben"),
        (["r1", 2, True], "r1"),
        (["snapshot-002@book/old.md", 2, True], "snapshot-002@book/old.md"),
    ],
)
def test_a_carried_run_with_no_author_is_covered(isolated_config, run, after):
    draft = make_draft(FOUR)
    runs = {name: {"skill": "x"} for name in ("r1", "snapshot-002@book/old.md")}
    entry = _carried_line([run, ["cara", 2]], agents=runs)
    add_lines(draft, "ana", [entry, _claim("d2", ["e1"], FOUR, ["e1"], AGENTS)])

    found = labelled(draft, [])
    assert by_author(found) == {after: 2, "cara": 2}
    assert ("declared" in found.labels.agents) == (after == "declared")
    person_step(draft)
    assert _store.cached(draft, _store.load(draft))


def test_a_carried_block_with_no_author_is_covered(isolated_config):
    code = "```\ncode\n```\n"
    draft = make_draft(code)
    entry = _line("e1", [], ("", code), ops=[["cu", "code", code, ["person", 1, True]]])
    add_lines(draft, "ana", [entry, _claim("d2", ["e1"], code, ["e1"], BEN)])

    assert by_author(labelled(draft, [])) == {"declared:ben": 1}


def test_agents_named_only_by_an_earlier_declaration_are_still_agents(isolated_config):
    draft = make_draft(FOUR)
    guess = _guess("one\n")
    merge = _carried_line([["declared", 4, True]]) | {"id": "e3", "prev": ["d2"]}
    merge |= {"kind": "merge", "ops": [["d", 1], *merge["ops"]]}
    first = _claim("d2", ["e1"], "one\n", ["e1"], AGENTS)
    second = _claim("d4", ["e3"], FOUR, ["e1", "e3"], BEN)
    add_lines(draft, "ana", [guess, first, merge, second])

    found = labelled(draft, [])
    assert by_author(found) == {"declared": 4}
    assert "declared" in found.labels.agents


def test_kept_is_written_less_removed(isolated_config):
    draft = make_draft(f"{TEN}\n")
    take(draft, trigger=MANUAL, label="old", with_dossier=True, records=False)
    write(draft, "one two three four five six new\n")
    person_step(draft)
    write(draft, "one two new last\n")
    with writing_as("ana"):
        person_step(draft)
    before = labelled(draft, []).labels
    _declared(draft)

    found = labelled(draft, []).labels
    assert before.removed == {("person", "person"): 4, ("ana", "person"): 4}
    assert found.removed == {("declared", "declared"): 4, ("ana", "declared"): 4}
    assert _balanced(before) and _balanced(found)


def test_words_a_move_took_away_are_not_counted_as_cut(isolated_config):
    draft = make_draft("one\n")
    moved = _line("e2", ["e1"], (FOUR, "one\n"), ops=[["k", 1], ["d", 3]], carried_to="b.md")
    add_lines(draft, "ana", [_guess(), moved, _claim("d3", ["e2"], "one\n", ["e1"], AGENTS)])

    assert not labelled(draft, []).labels.removed


@pytest.mark.parametrize("bad", ["NO", "agents", "declared", "declared:ben"])
def test_a_declared_name_no_one_can_have_is_damage(isolated_config, bad):
    draft = make_draft(FOUR)
    add_lines(draft, "ana", [_guess(), _claim("d2", ["e1"], FOUR, ["e1"], {"person": bad})])
    with pytest.raises(JournalRefused, match="no one can be"):
        labelled(draft, [])


def test_a_carried_name_no_one_can_have_is_damage(isolated_config):
    draft = make_draft(FOUR)
    add_lines(draft, "ana", [_carried_line([["declared:NO", 4, True]])])
    with pytest.raises(JournalRefused, match="no one can be"):
        labelled(draft, [])


@pytest.mark.parametrize("missing", ["covers", "declared_by"])
def test_a_declaration_missing_a_field_is_damage(isolated_config, missing):
    draft = make_draft(FOUR)
    claim = _claim("d2", ["e1"], FOUR, ["e1"], BEN)
    del claim[missing]
    add_lines(draft, "ana", [_guess(), claim])
    with pytest.raises(JournalRefused, match=missing):
        labelled(draft, [])


@pytest.mark.parametrize(("by", "who"), [(BEN, "declared:ben"), (AGENTS, "declared")])
def test_a_carry_takes_declared_labels_along(isolated_config, by, who):
    source, target = make_draft("one two\n", "a.md"), make_draft("three\n", "b.md")
    for draft in (source, target):
        person_step(draft)
    _declared(source, by)
    after = "three\n\none two\n"
    with carrying(Carried(source, target, after, (7, 15), [(0, 8)], (0, 8))) as files:
        for path, raw in files.items():
            path.write_bytes(raw)
    write(target, after)

    assert journal(target)[-1]["ops"][-1] == ["c", "one two", [[who, 2, True]]]
    found = labelled(target, [])
    assert by_author(found) == {"person": 1, who: 2}
    assert ("declared" in found.labels.agents) == (who == "declared")


def _stepped(draft, text, by, told):
    state, entry = _store.step(_store.load(draft), text, False, by, told)
    write(draft, text)
    _store.commit(draft, state, [entry], text)
    return entry


def test_a_declared_step_and_its_correction(isolated_config):
    draft = _old_draft()
    entry = _stepped(draft, "one two three four live\n", BEN, {"declared_by": "ana"})
    found = labelled(draft, [])
    assert (entry["kind"], entry["declared_by"]) == ("edit", "ana")
    assert "inferred" not in entry
    assert by_author(found) == {"person": 4, "declared:ben": 1}
    assert inferred(_store.load(draft).entries) == [True] * 5

    claim = _claim("d9", [entry["id"]], "one two three four live\n", [entry["id"]], AGENTS)
    add_lines(draft, "ana", [claim])
    assert by_author(labelled(draft, [])) == {"person": 4, "declared": 1}


@pytest.mark.parametrize(("told", "kind"), [({"declared_by": "ana"}, "edit"), (None, "restore")])
def test_a_declared_step_back_to_a_known_text(isolated_config, told, kind):
    draft = _old_draft()
    write(draft, "one two\n")
    person_step(draft)
    entry = _stepped(draft, FOUR, BEN, told)

    assert entry["kind"] == kind
    who = {"edit": {"person": 2, "declared:ben": 2}, "restore": {"person": 4}}[kind]
    assert by_author(labelled(draft, [])) == who


def _two_heads(draft, theirs):
    ours = _line("e2", ["e1"], (FOUR, "one two\n"), ops=[["k", 2], ["d", 2]])
    theirs = _line("e3", ["e1"], (FOUR, theirs), ops=[["k", 2], ["d", 2]], by=BEN)
    add_lines(draft, "ana", [_guess(), ours])
    add_lines(draft, "ben", [theirs])


def test_a_declared_step_on_two_lines_of_work(isolated_config):
    draft = make_draft("one two\n")
    _two_heads(draft, "one two.\n")
    entry = _stepped(draft, "one two new\n", AGENTS, {"declared_by": "ana"})

    assert (entry["kind"], entry["declared_by"]) == ("merge", "ana")
    assert by_author(labelled(draft, [])) == {"person": 2, "declared": 1}


def test_a_declared_step_joins_equal_lines_of_work_as_the_person_who_says_so(isolated_config):
    draft = make_draft("one two\n")
    _two_heads(draft, "one two\n")
    state = _store.load(draft)
    state, _ = _store.step(state, "one two new\n", False, BEN, {"declared_by": "ana"})

    merge, edit = state.entries[-2:]
    assert (merge["kind"], merge["by"]) == ("merge", {"person": "ana"})
    assert credited(edit) == "declared:ben"


def test_what_is_read_never_changes_what_is_recorded():
    entries = [_guess(), _claim("d2", ["e1"], FOUR, ["e1"], BEN)]
    read = overlaid(entries)

    assert (read[0]["by"], read[0]["declared_by"]) == (BEN, "ana")
    assert entries[0] == _guess()
    assert overlaid(entries[:1]) == entries[:1]
    assert credited({"by": agent("r1")}) == "r1"


def test_correcting_a_declared_merge_leaves_what_it_brought_in(isolated_config):
    longer, whole = "one two three guessed words here\n", "one two three guessed words here live\n"
    draft = make_draft(longer)
    add_lines(draft, "ana", [_guess("one two three\n")])
    add_lines(draft, "ben", [_guess(longer) | {"id": "e2"}])
    entry = _stepped(draft, whole, BEN, {"declared_by": "ana"})
    before = labelled(draft, []).labels
    claim = _claim("d9", [entry["id"]], whole, [entry["id"]], {"person": "cara"})
    add_lines(draft, "ana", [claim])

    assert entry["kind"] == "merge"
    assert Counter(before.authors) == {"person": 6, "declared:ben": 1}
    found = labelled(draft, []).labels
    assert Counter(found.authors) == {"person": 6, "declared:cara": 1}
    assert before.written == {"person": 9, "declared:ben": 1}
    assert found.written == {"person": 9, "declared:cara": 1}


@pytest.mark.parametrize("kind", ["edit", "declare"])
def test_a_person_recorded_under_a_declared_label_is_damage(isolated_config, kind):
    draft = make_draft(FOUR)
    by = {"person": "declared:ben"}
    lines = [_guess(), _claim("d2", ["e1"], FOUR, ["e1"], by)]
    add_lines(draft, "ana", lines if kind == "declare" else [_guess() | {"by": by}])
    with pytest.raises(JournalRefused, match="no one can be"):
        labelled(draft, [])


@pytest.mark.parametrize("bad", ["NO", "declared:ana", "agents", None, 5])
@pytest.mark.parametrize("kind", ["edit", "declare"])
def test_a_declaration_by_no_one_is_damage(isolated_config, kind, bad):
    draft = make_draft(FOUR)
    claim = _claim("d2", ["e1"], FOUR, ["e1"], BEN) | {"declared_by": bad}
    step = _guess() | {"declared_by": bad}
    add_lines(draft, "ana", [_guess(), claim] if kind == "declare" else [step])
    with pytest.raises(JournalRefused, match="no one can be"):
        labelled(draft, [])


def test_an_unknown_covered_entry_is_ignored(isolated_config):
    draft = make_draft(FOUR)
    add_lines(draft, "ana", [_guess(), _claim("d2", ["e1"], FOUR, ["e1", "gone"], BEN)])

    assert by_author(labelled(draft, [])) == {"declared:ben": 4}
