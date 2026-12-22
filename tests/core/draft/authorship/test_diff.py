import random

import pytest

from chitragupta.core.draft.authorship._diff import operations
from chitragupta.core.draft.authorship._labels import Labels, applied, entry_of, replayed
from chitragupta.core.draft.authorship._units import units
from tests.core.draft.authorship import old_labelling

E1 = "A digital twin mirrors a physical asset. It receives sensor data from the asset.\n"
E2 = (
    "A digital twin mirrors a physical asset. It is updated with sensor data from the asset. "
    "The twin can also send commands back.\n"
)
E3 = (
    "A digital twin mirrors a physical asset. It is fed sensor data from the asset. "
    "The twin can send commands back.\n"
)
E4 = E3.replace("mirrors", "is a live model of")
E5 = E4.replace("commands", "set-points")

ANA = {"person": "ana"}
BEN = {"person": "ben"}


def _agent(run):
    return {"agent": run, "skill": "draft-reviser", "harness": "claude-code", "for": "ana"}


def _history(steps, is_tex=False):
    entries, labels, before = [], Labels(), []
    for number, (text, author) in enumerate(steps):
        after = units(text, is_tex)
        entry = entry_of(labels, operations(before, after), author)
        entry |= {"id": f"e{number + 1}", "kind": "edit", "to": f"f{number + 1}"}
        entry["prev"] = [f"e{number}"] if number else []
        labels, before = applied(labels, entry), after
        entries.append(entry)
    return entries, labels


def _runs(labels):
    found = []
    for author in labels.authors:
        if found and found[-1][0] == author:
            found[-1][1] += 1
        else:
            found.append([author, 1])
    return [tuple(run) for run in found]


def test_the_pages_first_example():
    steps = [(E1, ANA), (E2, _agent("r7")), (E3, BEN), (E4, _agent("r8")), (E5, ANA)]

    entries, labels = _history(steps)

    assert [entry["ops"] for entry in entries[1:]] == [
        [
            ["k", 8],
            ["d", 1],
            ["i", "is updated with"],
            ["k", 5],
            ["i", "The twin can also send commands back"],
        ],
        [["k", 9], ["d", 2], ["i", "fed"], ["k", 8], ["d", 1], ["k", 3]],
        [["k", 3], ["d", 1], ["i", "is a live model of"], ["k", 17]],
        [["k", 23], ["d", 1], ["i", "set-points"], ["k", 1]],
    ]
    assert [entry["removed"] for entry in entries] == [
        {},
        {"ana": 1},
        {"r7": 3},
        {"ana": 1},
        {"r7": 1},
    ]
    assert _runs(labels) == [
        ("ana", 3),
        ("r8", 5),
        ("ana", 4),
        ("r7", 1),
        ("ben", 1),
        ("ana", 5),
        ("r7", 4),
        ("ana", 1),
        ("r7", 1),
    ]
    assert labels.written == {"ana": 15, "r7": 10, "ben": 1, "r8": 5}


EQUATION = "$$\nx = a + b\n$$\n"
CODE = "```\nx = 0.0\nfor k in range(10):\n    x = a * x + b\n```\n"
FIGURE = "<!-- figure: figures/step-response -->\n"
WORDS = " ".join(f"w{number}" for number in range(14))


def test_the_pages_second_example():
    first = f"{WORDS}\n\n{EQUATION}"
    second = f"{first}\none two three four five six\n\n{CODE}\n{FIGURE}"
    third = (
        second.replace("a + b\n$$", "a - b\n$$")
        .replace("0.0", "1.0")
        .replace("range(10)", "range(20)")
        + "\nseven eight\n"
    )

    entries, labels = _history([(first, ANA), (second, _agent("r9")), (third, BEN)])

    assert entries[0]["ops"] == [["i", WORDS], ["u", "equation", EQUATION.strip()]]
    assert entries[1]["ops"] == [
        ["k", 15],
        ["i", "one two three four five six"],
        ["u", "code", CODE.strip()],
        ["u", "figure", "figures/step-response"],
    ]
    assert entries[2]["ops"] == [["k", 23], ["i", "seven eight"]]
    assert labels.written == {"ana": 15, "r9": 8, "ben": 2}


def _step(before, after, is_tex=False):
    entries, labels = _history([(before, ANA), (after, BEN)], is_tex)
    return entries[1], labels


def test_moved_block_keeps_its_author():
    entry, labels = _step(f"{WORDS}\n\n{CODE}", f"{CODE}\n{WORDS}\n")

    assert entry["ops"] == [["m", 14], ["k", 14], ["d", 1]]
    assert entry["removed"] == {}
    assert labels.written == {"ana": 15}
    assert labels.authors == ["ana"] * 15


def test_two_swapped_blocks_keep_their_authors():
    entry, labels = _step(f"{CODE}\n{EQUATION}", f"{EQUATION}\n{CODE}")

    assert labels.authors == ["ana", "ana"]
    assert entry["removed"] == {}


def test_a_deleted_block_is_removed():
    entry, labels = _step(f"{WORDS}\n\n{CODE}", f"{WORDS}\n")

    assert entry["ops"] == [["k", 14], ["d", 1]]
    assert entry["removed"] == {"ana": 1}


def test_renamed_figure_is_new():
    _, labels = _step(FIGURE, FIGURE.replace("step", "other"))

    assert labels.authors == ["ben"]


def _labelled(name):
    return f"<!-- equation: {name} -->\n<!-- math -->\n```\nx = 1\n```\n"


def test_relabelled_equation_is_new():
    assert _step(_labelled("a"), _labelled("b"))[1].authors == ["ben"]


def test_an_equation_given_a_label_is_the_same():
    bare = _labelled("a").split("\n", 1)[1]

    assert _step(bare, _labelled("a"))[1].authors == ["ana"]


def test_a_labelled_equation_moved_and_edited_is_the_same():
    before = f"{WORDS}\n\n{_labelled('a')}"
    after = f"{_labelled('a').replace('x = 1', 'x = 2')}\n{WORDS}\n"

    assert _step(before, after)[1].authors == ["ana"] * 15


def test_split_code_block_second_part_is_new():
    _, labels = _step("```\na\nb\n```\n", "```\na\n```\n\n```\nb\n```\n")

    assert labels.authors == ["ana", "ben"]


def test_a_block_is_never_matched_to_another_kind():
    assert _step(CODE, EQUATION)[1].authors == ["ben"]


SHORT = "alpha beta gamma delta epsilon zeta eta theta."
LONG = "one two three four five six seven eight nine ten eleven twelve."


def test_moved_prose_keeps_its_author():
    entry, labels = _step(f"{SHORT}\n\n{LONG}\n", f"{LONG}\n\n{SHORT}\n")

    assert entry["ops"] == [["d", 8], ["k", 12], *(["m", at] for at in range(8))]
    assert entry["removed"] == {}
    assert labels.written == {"ana": 20}
    assert labels.authors == ["ana"] * 20


def test_five_moved_words_keep_their_author_and_four_do_not():
    assert _step(f"a b c d e {LONG}", f"{LONG} a b c d e")[1].authors == ["ana"] * 17
    assert _step(f"a b c d {LONG}", f"{LONG} a b c d")[1].authors == ["ana"] * 12 + ["ben"] * 4


def test_a_word_changed_inside_moved_prose_is_the_movers():
    entry, labels = _step(f"a b c d e old f g h i j {LONG}", f"{LONG} a b c d e new f g h i j")

    assert _runs(labels) == [("ana", 17), ("ben", 1), ("ana", 5)]
    assert entry["removed"] == {"ana": 1}


def test_moved_prose_wins_over_a_stray_word_that_stayed():
    before = f"the cat sat on the mat today. {LONG}"
    after = f"look at the dog. {LONG} the cat sat on the mat today."

    entry, labels = _step(before, after)

    assert _runs(labels) == [("ben", 4), ("ana", 19)]
    assert entry["removed"] == {}


def test_copied_prose_is_the_copiers():
    _, labels = _step(f"{SHORT} {LONG}", f"{SHORT} {LONG} {SHORT}")

    assert _runs(labels) == [("ana", 20), ("ben", 8)]


def test_prose_deleted_once_and_inserted_twice_is_moved_once():
    _, labels = _step(f"{SHORT} {LONG}", f"{LONG} {SHORT} {SHORT}")

    assert _runs(labels) == [("ana", 20), ("ben", 8)]


def test_moved_prose_that_overlaps_a_longer_move_keeps_its_rest():
    rest = "p q r s t u v w"
    before = f"{SHORT} {rest} {LONG} {LONG}"
    after = f"{LONG} {LONG} {SHORT} p q {rest}"

    _, labels = _step(before, after)

    assert _runs(labels) == [("ana", 34), ("ben", 2), ("ana", 6)]


def test_a_moved_section_keeps_its_prose_and_blocks():
    section = f"{SHORT}\n\n{EQUATION}\nkappa lambda mu nu xi\n\n"

    entry, labels = _step(f"{section}{LONG}\n", f"{LONG}\n\n{section}")

    assert labels.authors == ["ana"] * 26
    assert entry["removed"] == {}


VOCABULARY = [f"w{number}" for number in range(40)]


def _mutated(rng, words):
    words = list(words)
    for _ in range(rng.randint(1, 3)):
        at = rng.randint(0, len(words))
        words[at : at + rng.randint(0, 4)] = rng.choices(VOCABULARY, k=rng.randint(0, 5))
    return words


def _laid_out(rng, words):
    parts = [" ".join(words[at : at + 7]) for at in range(0, len(words), 7)]
    for block in (EQUATION, CODE):
        if rng.random() < 0.5:
            parts.insert(rng.randint(0, len(parts)), block)
    return "\n\n".join(parts) + "\n"


@pytest.mark.parametrize("seed", range(500))
def test_word_labels_match_the_old_labelling(seed):
    rng = random.Random(seed)
    words = rng.choices(VOCABULARY, k=20)
    steps = []
    for number in range(6):
        author = _agent(f"r{number}") if rng.random() < 0.5 else ANA
        steps.append((_laid_out(rng, words), author))
        words = _mutated(rng, words)

    _, labels = _history(steps)

    old = old_labelling.attribute(
        [
            old_labelling.State(text, f"f{number}", author.get("agent"), False)
            for number, (text, author) in enumerate(steps)
        ]
    )
    last = units(steps[-1][0], False)
    found = [
        author for author, unit in zip(labels.authors, last, strict=True) if unit.kind == "word"
    ]
    assert found == ["ana" if label is None else label.run for label in old.labels]


@pytest.mark.parametrize("seed", range(50))
def test_replaying_gives_the_same_labels_and_units(seed):
    rng = random.Random(seed)
    words = rng.choices(VOCABULARY, k=20)
    steps = []
    for number in range(5):
        steps.append((_laid_out(rng, words), rng.choice([ANA, BEN, _agent(f"r{number}")])))
        words = _mutated(rng, words)

    entries, labels = _history(steps)
    again, found = replayed(entries)

    assert again == labels
    last = units(steps[-1][0], False)
    assert [(unit.kind, unit.text, unit.key) for unit in found] == [
        (unit.kind, unit.text, unit.key) for unit in last
    ]


def test_a_restore_takes_labels_back_and_keeps_the_totals():
    entries, labels = _history([(E1, ANA), (E2, _agent("r7")), (E3, BEN)])
    restore = {"id": "e4", "prev": ["e3"], "kind": "restore", "to": "f2", "by": ANA}
    restore["labels_of"] = "e2"

    after, found = replayed([*entries, restore])

    then, _ = replayed(entries, upto="e2")
    assert after.authors == then.authors
    assert after.written == labels.written
    assert [unit.text for unit in found] == [unit.text for unit in units(E2, False)]


def test_a_run_keeps_the_skill_it_was_given_last():
    first = _agent("r1") | {"skill": None}
    entries, labels = _history([(E1, first), (E2, _agent("r1"))])

    assert labels.agents["r1"]["skill"] == "draft-reviser"
