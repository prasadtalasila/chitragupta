import random

import pytest

from chitragupta.core.draft.authorship import (
    Run,
    _files,
    _store,
    finish,
    labelled,
    person_step,
    start,
)
from chitragupta.core.draft.authorship._labels import inferred, replayed
from chitragupta.core.draft.authorship._origin import origin_of
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._rollback import rollback
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import MANUAL
from chitragupta.core.draft.spec import digest
from tests.core.draft.authorship.helpers import (
    add_lines,
    apart,
    by_author,
    journal,
    make_draft,
    tree,
    write,
    writing_as,
)

WROTE = "The twin receives sensor data from the asset.\n"
ANA = "The twin streams sensor data from the asset.\n"
BEN = "The twin receives live sensor data from the physical asset.\n"
MERGED = "The twin streams live sensor data directly from the physical asset.\n"
RUN = Run("codex", "s1", skill="draft-reviser")


def _line(name, prev, texts, by, ops, removed):
    before, after = (digest(text) for text in texts)
    at = f"2026-12-22T0{name[1]}:00:00Z"
    told = {"v": 1, "id": name, "prev": prev, "kind": "edit", "at": at}
    return told | {"from": before, "to": after, "by": by, "ops": ops, "removed": removed}


def _worked_example():
    draft = make_draft(MERGED)
    run = {"agent": "r7", "skill": "draft-reviser", "harness": "codex", "for": "ana"}
    e1 = _line("e1", [], ("", WROTE), run, [["i", WROTE.strip(" .\n")]], {})
    e2_ops = [["k", 2], ["d", 1], ["i", "streams"], ["k", 5]]
    e2 = _line("e2", ["e1"], (WROTE, ANA), {"person": "ana"}, e2_ops, {"r7": 1})
    e3_ops = [["k", 3], ["i", "live"], ["k", 4], ["i", "physical"], ["k", 1]]
    e3 = _line("e3", ["e1"], (WROTE, BEN), {"person": "ben"}, e3_ops, {})
    add_lines(draft, "ana", [e1, e2])
    add_lines(draft, "ben", [e3])
    return draft


def _merges(draft, name):
    return [entry for entry in journal(draft, name) if entry["kind"] == "merge"]


def _whose(draft):
    found = labelled(draft, [])
    return [(unit.text, who) for unit, who in zip(found.units, found.labels.authors, strict=True)]


def _run_wrote(text):
    draft = make_draft()
    start(draft, RUN)
    write(draft, text)
    finish(draft, RUN)
    return draft


def _shares(draft):
    found = labelled(draft, [])
    counts = {}
    for who in found.labels.authors:
        who = "agents" if who in found.labels.agents else who
        counts[who] = counts.get(who, 0) + 1
    return counts


def test_the_worked_example(isolated_config):
    draft = _worked_example()
    with writing_as("ana"):
        person_step(draft)

    entry = journal(draft, "ana")[-1]
    assert (entry["kind"], entry["prev"]) == ("merge", ["e2", "e3"])
    assert (entry["by"], entry["removed"]) == ({"person": "ana"}, {})
    assert (entry["from"], entry["to"]) == (digest(ANA), digest(MERGED))
    assert entry["ops"] == [
        ["k", 3],
        ["c", "live", [["ben", 1]]],
        ["k", 2],
        ["i", "directly"],
        ["k", 2],
        ["c", "physical", [["ben", 1]]],
        ["k", 1],
    ]
    found = labelled(draft, [])
    assert by_author(found) == {"r7": 7, "ana": 2, "ben": 2}
    assert found.labels.written == {"r7": 8, "ana": 2, "ben": 2}
    assert list(found.labels.agents) == ["r7"]


def test_a_report_before_the_merge_agrees_and_writes_nothing(isolated_config):
    draft = _worked_example()
    before = tree(dossier_dir(draft))
    with writing_as("ana"):
        early = labelled(draft, [])
        assert tree(dossier_dir(draft)) == before
        person_step(draft)
        late = labelled(draft, [])

    assert early.unrecorded and not late.unrecorded
    assert (early.labels, early.units) == (late.labels, late.units)


def test_the_same_word_typed_twice_goes_to_the_longer_run(isolated_config):
    draft = _run_wrote("The twin receives sensor data.\n")
    both = "The twin streams live sensor data.\n"
    apart(draft, ("ana", "The twin streams sensor data.\n"), ("ben", both))
    write(draft, both)
    person_step(draft)

    assert dict(_whose(draft))["streams"] == "ben"
    assert _shares(draft) == {"agents": 4, "ben": 2}
    [merge] = _merges(draft, "person")
    assert merge["ops"] == [["k", 2], ["d", 1], ["c", "streams live", [["ben", 2]]], ["k", 2]]


def test_a_tie_goes_to_the_first_head(isolated_config):
    draft = _run_wrote("The twin receives data.\n")
    apart(
        draft,
        ("ben", "One day the twin streams fast.\n"),
        ("ana", "Slowly the twin streams data here.\n"),
    )
    write(draft, "the twin streams\n")
    person_step(draft)

    assert dict(_whose(draft))["streams"] == "ben"


def test_old_history_worked_out_twice_counts_once(isolated_config):
    draft = make_draft("one two three\n")
    take(draft, trigger=MANUAL, label="old", with_dossier=True, records=False)
    apart(draft, ("ana", "one two three\n"), ("ben", "one two three\n"))
    person_step(draft)

    found = labelled(draft, [])
    assert found.labels.written == {"person": 3}
    assert len(_store.load(draft).entries) == 1


def _merged_twice():
    draft = _run_wrote(WROTE)
    apart(draft, ("ana", ANA), ("ben", BEN))
    apart(draft, ("ana", MERGED), ("ben", MERGED))
    write(draft, MERGED)
    return draft


def test_both_record_the_same_merge(isolated_config):
    draft = _merged_twice()
    before = tree(_files.folder(draft) / "journal")
    person_step(draft)

    assert tree(_files.folder(draft) / "journal") == before
    found = labelled(draft, [])
    assert not found.unrecorded
    assert found.units[0].start == 0
    assert dict(_whose(draft))["directly"] == "ana"
    assert (found.labels.written["ana"], found.labels.written["ben"]) == (2, 3)


def test_a_change_after_the_same_merge_settles_it_first(isolated_config):
    draft = _merged_twice()
    write(draft, MERGED + "\nLast.\n")
    with writing_as("cy"):
        person_step(draft)

    merge, edit = journal(draft, "cy")
    assert (merge["kind"], len(merge["prev"]), merge["ops"]) == ("merge", 2, [["k", 11]])
    assert (edit["kind"], edit["prev"]) == ("edit", [merge["id"]])
    assert edit["ops"] == [["k", 11], ["i", "Last"]]


def test_heads_that_agree_on_an_empty_draft(isolated_config):
    draft = _run_wrote("one two\n")
    apart(draft, ("ana", ""), ("ben", ""))
    write(draft, "three\n")
    with writing_as("cy"):
        person_step(draft)

    merge, edit = journal(draft, "cy")
    assert (merge["ops"], edit["ops"]) == ([], [["i", "three"]])


def test_three_heads(isolated_config):
    draft = _run_wrote(WROTE)
    apart(draft, ("ana", ANA), ("ben", BEN), ("cy", WROTE + "\nIt drifts.\n"))
    write(draft, MERGED + "\nIt drifts.\n")
    with writing_as("ana"):
        person_step(draft)

    [merge] = _merges(draft, "ana")
    assert len(merge["prev"]) == 3
    assert _shares(draft) == {"agents": 7, "ana": 2, "ben": 2, "cy": 2}


def test_a_merge_at_the_end_of_a_run_is_the_runs(isolated_config):
    draft = _run_wrote(WROTE)
    apart(draft, ("ana", ANA), ("ben", BEN))
    write(draft, ANA)
    start(draft, RUN)
    folder = _files.folder(draft)
    held = (folder / "open.json").read_bytes()
    draft = _worked_example()
    (_files.folder(draft) / "open.json").write_bytes(held)
    finish(draft, RUN)

    found = labelled(draft, [])
    runs = [who for text, who in _whose(draft) if text == "directly"]
    assert runs[0] in found.labels.agents


def test_equations_code_figures_and_moved_prose_keep_their_authors(isolated_config):
    first, second = "alpha beta gamma delta epsilon zeta.\n", "one two three four five six.\n"
    draft = _run_wrote(f"{first}\n{second}")
    apart(
        draft,
        ("ana", f"{first}\n{second}\n$$\nx = a\n$$\n"),
        ("ben", f"{first}\n{second}\n```\ncode\n```\n\n<!-- figure: figures/step -->\n"),
    )
    whole = "$$\nx = a\n$$\n\n```\ncode\n```\n\n<!-- figure: figures/step -->\n"
    write(draft, f"{second}\n{first}\n{whole}")
    with writing_as("cy"):
        person_step(draft)

    assert _shares(draft) == {"agents": 12, "ana": 1, "ben": 2}
    [merge] = _merges(draft, "cy")
    assert {op[0] for op in merge["ops"]} >= {"m", "cu"}


def test_a_moved_word_another_head_claims(isolated_config):
    moved = "alpha beta gamma delta epsilon"
    draft = _run_wrote("one two three four five six seven.\n")
    apart(
        draft,
        ("ana", f"{moved}.\n\none two three four five six seven.\n"),
        ("ben", f"one two three four five six seven.\n\n{moved} zeta eta.\n"),
    )
    write(draft, f"one two three four five six seven.\n\n{moved} zeta eta.\n")
    person_step(draft)

    assert _shares(draft) == {"agents": 7, "ben": 7}


def test_a_unit_both_made_goes_to_the_longer_run(isolated_config):
    draft = _run_wrote("one two.\n")
    code = "```\ncode\n```\n"
    apart(draft, ("ana", f"{code}\none.\n"), ("ben", f"one two.\n\n{code}\nthree\n"))
    write(draft, f"one two.\n\n{code}\nthree\n")
    person_step(draft)

    assert _shares(draft) == {"agents": 2, "ben": 2}


def test_a_tex_draft_merges(isolated_config):
    draft = make_draft(name="ch.tex")
    start(draft, RUN)
    write(draft, WROTE)
    finish(draft, RUN)
    apart(draft, ("ana", ANA), ("ben", BEN))
    write(draft, MERGED)
    with writing_as("ana"):
        person_step(draft)

    assert _shares(draft) == {"agents": 7, "ana": 2, "ben": 2}


def test_a_worked_out_author_stays_marked(isolated_config):
    draft = make_draft("one two\n")
    apart(draft, ("ana", "one two\n"), ("ben", "one two three\n"))
    write(draft, "one two three four\n")
    with writing_as("cy"):
        person_step(draft)

    [merge] = _merges(draft, "cy")
    assert merge["ops"] == [["k", 2], ["c", "three", [["person", 1, True]]], ["i", "four"]]
    assert inferred(_store.load(draft).entries) == [True, True, True, False]


def test_an_unrecorded_merge_during_a_run_is_a_guess(isolated_config):
    draft = _run_wrote(WROTE)
    start(draft, RUN)
    apart(draft, ("ana", ANA), ("ben", BEN), record=person_step)
    write(draft, MERGED)

    assert [run for run in origin_of(draft).runs if len(run) > 2] == [["person", 1, True]]


def test_conflict_markers_then_their_removal(isolated_config):
    draft = _run_wrote(WROTE)
    apart(draft, ("ana", ANA), ("ben", BEN))
    write(draft, f"<<<<<<< HEAD\n{ANA}=======\n{BEN}>>>>>>> ben\n")
    with writing_as("ana"):
        person_step(draft)
        write(draft, MERGED)
        person_step(draft)

    assert _shares(draft) == {"agents": 7, "ana": 2, "ben": 2}


def test_union_merged_lines_in_one_file(isolated_config):
    draft = _run_wrote(WROTE)
    apart(draft, ("ana", ANA), ("ana", BEN))
    write(draft, MERGED)
    with writing_as("ana"):
        person_step(draft)

    assert _shares(draft) == {"agents": 7, "ana": 4}


@pytest.mark.parametrize("again", ["merge", "edit", "restore"])
def test_the_sidecar_is_rebuilt_after_a_merge(isolated_config, again):
    draft = _worked_example()
    with writing_as("ana"):
        person_step(draft)
        if again != "merge":
            write(draft, BEN if again == "restore" else MERGED + "\nLast.\n")
            person_step(draft)
        before = labelled(draft, [])
        (_files.folder(draft) / "labels.json").unlink()
        after = labelled(draft, [])

    assert journal(draft, "ana")[-1]["kind"] == again
    assert after.labels == before.labels
    assert replayed(_store.load(draft).entries)[0] == before.labels


def test_several_new_words_are_one_operation(isolated_config):
    draft = _run_wrote(WROTE)
    apart(draft, ("ana", ANA), ("ben", ANA + "\nIt drifts.\n"))
    write(draft, "So then the twin " + ANA + "\nIt drifts.\n")
    person_step(draft)

    assert _merges(draft, "person")[0]["ops"][0] == ["i", "So then the twin"]


BLOCKS = [
    "alpha beta gamma delta epsilon zeta\n",
    "one two three four five six seven\n",
    "the twin and the asset and the twin\n",
    "$$\nx = a \\label{eq:x}\n$$\n",
    "```\ncode\n```\n",
    "<!-- figure: figures/step -->\n",
]


def _changed(rng, blocks):
    found = list(blocks)
    for _ in range(rng.randint(1, 3)):
        at = rng.randrange(len(found) + 1)
        act = rng.choice(["add", "drop", "swap", "word"])
        if act == "add":
            found.insert(at, rng.choice(BLOCKS))
        elif act == "swap":
            rng.shuffle(found)
        elif found and act == "drop":
            found.pop(at - 1)
        elif found:
            found[at - 1] = found[at - 1].replace("the", rng.choice(["a", "this new"]))
    return found


@pytest.mark.parametrize("seed", range(40))
def test_any_merge_replays_to_the_merged_text(isolated_config, seed):
    rng = random.Random(seed)
    base = rng.sample(BLOCKS, 4)
    ana, ben = _changed(rng, base), _changed(rng, base)
    draft = _run_wrote("\n".join(base))
    apart(draft, ("ana", "\n".join(ana)), ("ben", "\n".join(ben)))
    merged = _changed(rng, rng.sample([*ana, *ben], len(ana)))
    write(draft, "\n".join(merged))
    with writing_as("cy"):
        person_step(draft)
    before = labelled(draft, [])
    for name in ("labels.json", "head.md"):
        (_files.folder(draft) / name).unlink(missing_ok=True)

    labels, found = replayed(_store.load(draft).entries)
    assert [(unit.kind, unit.text) for unit in found if unit.kind == "word"] == [
        (unit.kind, unit.text) for unit in before.units if unit.kind == "word"
    ]
    assert [unit.kind for unit in found] == [unit.kind for unit in before.units]
    assert labels == before.labels


def test_rollback_on_two_heads(isolated_config):
    draft = _run_wrote(WROTE)
    take(draft, trigger=MANUAL, label="first", with_dossier=True)
    apart(draft, ("ana", ANA), ("ben", BEN))
    write(draft, MERGED)
    with writing_as("ana"):
        rollback(draft, "first")

    merge, back = journal(draft, "ana")[-2:]
    assert (merge["kind"], back["kind"], back["prev"]) == ("merge", "restore", [merge["id"]])
    assert _shares(draft) == {"agents": 8}
