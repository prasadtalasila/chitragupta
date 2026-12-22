import json
import os

import pytest

from chitragupta.core import _journal, config, events
from chitragupta.core._file_lock import is_held
from chitragupta.core._journal import NotWritten, recover
from chitragupta.core.draft.authorship import (
    Run,
    _files,
    _store,
    finish,
    labelled,
    person_step,
    start,
)
from chitragupta.core.draft.authorship import _carry as _carry_labels
from chitragupta.core.draft.authorship._labels import inferred
from chitragupta.core.draft.carry import Answers, apply
from chitragupta.core.draft.carry.apply import apply_carry
from chitragupta.core.draft.carry.command import build_carry
from chitragupta.core.draft.carry.plan import Request, plan_carry
from chitragupta.core.draft.carry.undo import undo_carry
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._versions import AGENT_RUN, RunMark, take
from chitragupta.core.refusals import Conflict
from tests.core.draft.authorship.helpers import apart, journal, tree, writing_as

PERSON = "person"
A, B = Run("codex", "s1", "survey-writer"), Run("codex", "s2", "draft-reviser")
OLD_RUN = RunMark(phase="start", skill=None, harness="codex", session="s1")
OLD_END = RunMark(phase="end", skill="survey-writer", harness="codex", session="s1")


def _draft(name, text):
    path = config.DRAFTS_DIR / "labels" / f"{name}.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    dossier_dir(path).mkdir(parents=True)
    (dossier_dir(path) / "scope.md").write_text("# Scope\n", encoding="utf-8", newline="\n")
    return path


def _write(draft, text, run=None):
    if run is not None:
        start(draft, run)
    draft.write_text(text, encoding="utf-8", newline="\n")
    if run is not None:
        finish(draft, run)
    else:
        start(draft, Run("codex", "none"))
        finish(draft, Run("codex", "none"))


@pytest.fixture
def source(sample):
    draft = _draft("source", "# Source\n")
    _write(draft, "# Source\n\n## Twins\n\nalpha beta gamma\n", A)
    _write(draft, "# Source\n\n## Twins\n\nalpha beta gamma mine\n")
    _write(draft, "# Source\n\n## Twins\n\nalpha beta gamma mine delta\n", B)
    return draft


@pytest.fixture
def target(sample):
    return _draft("target", "# Target\n\nalpha mine words\n")


def _carry(source, target, section="Twins", **kwargs):
    return apply_carry(plan_carry(source, target, Request(section=section, **kwargs)))


def _who(draft):
    found = labelled(draft, [])
    skills = {who: run["skill"] for who, run in found.labels.agents.items()}
    return [
        (unit.text, skills.get(who, who))
        for unit, who in zip(found.units, found.labels.authors, strict=True)
    ]


def _guessed(draft):
    state = _store.load(draft)
    marks = inferred(state.entries)
    return [unit.text for unit, mark in zip(state.units, marks, strict=True) if mark]


CARRIED = [
    ("Twins", "survey-writer"),
    ("alpha", "survey-writer"),
    ("beta", "survey-writer"),
    ("gamma", "survey-writer"),
    ("mine", PERSON),
    ("delta", "draft-reviser"),
]
OWN = [("Target", PERSON), ("alpha", PERSON), ("mine", PERSON), ("words", PERSON)]


@pytest.mark.parametrize("move", [False, True])
def test_each_carried_word_keeps_its_author(source, target, move):
    _carry(source, target, move=move)
    assert _who(target) == OWN + CARRIED
    assert not labelled(target, []).unrecorded
    assert _store.load(target).entries[-1]["carried_from"] == draft_relpath(source)
    assert not {"Twins", "beta", "delta"} & set(_guessed(target))


def test_repeated_words_beside_the_carried_text_keep_their_own_author(source, target):
    _write(target, "# Target\n\n## Twins\n\nalpha beta\n", B)
    _carry(source, target, before="Twins")
    theirs = [("Twins", "draft-reviser"), ("alpha", PERSON), ("beta", "draft-reviser")]
    assert _who(target)[1:] == CARRIED + theirs


def test_a_second_carry_keeps_the_first_authors(source, target, sample):
    third = _draft("third", "# Third\n")
    _carry(source, target)
    _carry(target, third)
    assert _who(third) == [("Third", PERSON), *CARRIED]


def test_kept_never_exceeds_written(source, target):
    _carry(source, target)
    found = labelled(target, []).labels
    kept = {who: found.authors.count(who) for who in found.authors}
    assert all(kept[who] <= found.written[who] for who in kept)


def test_a_copy_writes_nothing_beside_the_source(source, target):
    before = tree(dossier_dir(source))
    _carry(source, target)
    assert tree(dossier_dir(source)) == before


def test_a_move_records_that_the_words_left_the_source_not_that_they_were_cut(source, target):
    before = _store.load(source).labels.removed
    _carry(source, target, move=True)
    state = _store.load(source)
    assert _who(source) == [("Source", PERSON)]
    assert state.entries[-1]["carried_to"] == draft_relpath(target)
    assert state.labels.removed == before


def _snapshotted(name, words):
    draft = _draft(name, f"# {name}\n\n## {name} part\n\nDigital twins mirror assets.\n")
    take(draft, trigger=AGENT_RUN, with_dossier=True, run=OLD_RUN)
    base = draft.read_text(encoding="utf-8")
    draft.write_text(base + f"\n{words}\n", encoding="utf-8")
    take(draft, trigger=AGENT_RUN, with_dossier=True, run=OLD_END)
    draft.write_text(base + f"\n{words} near\n", encoding="utf-8")
    return draft


@pytest.mark.parametrize("move", [False, True])
def test_a_source_with_only_snapshots_gives_authors_marked_inferred(target, move):
    source = _snapshotted("Old", "They update live")
    assert not _files.journal_path(source).exists()
    _carry(source, target, section="Old part", move=move)
    assert _who(target)[-4:] == [
        ("They", "survey-writer"),
        ("update", "survey-writer"),
        ("live", "survey-writer"),
        ("near", PERSON),
    ]
    assert _guessed(target)[-4:] == ["They", "update", "live", "near"]
    assert _files.journal_path(source).exists() == move


def test_a_source_with_no_snapshot_gives_the_person_marked_inferred(target):
    source = _draft("bare", "# Bare\n\n## Part\n\nsome words\n")
    _carry(source, target, section="Part")
    assert _who(target)[-3:] == [("Part", PERSON), ("some", PERSON), ("words", PERSON)]
    assert _guessed(target)[-3:] == ["Part", "some", "words"]


def test_words_an_open_run_may_have_written_are_marked_inferred(source, target):
    start(source, A)
    text = source.read_text(encoding="utf-8").replace("delta", "delta unsure")
    source.write_text(text, encoding="utf-8")
    _carry(source, target)
    assert _guessed(target)[-1:] == ["unsure"]


def test_two_drafts_runs_with_one_snapshot_number_stay_two_runs(sample):
    source, target = _snapshotted("Old", "They update"), _snapshotted("New", "It waits")
    _carry(source, target, section="Old part")
    agents = labelled(target, []).labels.agents
    [own] = [who for who in agents if "@" not in who]
    [theirs] = [who for who in agents if "@" in who]
    assert theirs == f"{own}@{draft_relpath(source)}"
    third = _draft("third", "# Third\n")
    _carry(target, third, section="Old part")
    assert theirs in labelled(third, []).labels.agents


BLOCKS = (
    "# Source\n\n## Twins\n\n<!-- equation: lag -->\n<!-- math -->\n```\ns = r - w\n```\n\n"
    "```python\nrun()\n```\n\n<!-- figure: figures/loop -->\nThe loop.\n"
)


def _figure(draft, body):
    folder = draft.parent / "figures"
    folder.mkdir(exist_ok=True)
    (folder / "loop.tex").write_text(body, encoding="utf-8")
    (folder / "loop.txt").write_text("[loop]\n", encoding="utf-8")


def test_equations_code_and_figures_keep_their_creator_when_the_carry_renames_them(sample):
    source = _draft("source", "# Source\n")
    _figure(source, "source\n")
    _write(source, BLOCKS, A)
    taken = "<!-- equation: lag -->\n<!-- math -->\n```\nx = y\n```\n"
    target = config.DRAFTS_DIR / "labels-too" / "target.md"
    target.parent.mkdir()
    target.write_text(
        f"# Target\n\n{taken}\n<!-- figure: figures/loop -->\nOurs.\n", encoding="utf-8"
    )
    dossier_dir(target).mkdir(parents=True)
    (dossier_dir(target) / "scope.md").write_text("# Scope\n", encoding="utf-8")
    _figure(target, "target\n")
    answers = Answers(on_duplicate_figure="keep")
    _carry(source, target, answers=answers)
    found = labelled(target, [])
    blocks = [
        (unit.kind, who == PERSON)
        for unit, who in zip(found.units, found.labels.authors, strict=True)
        if unit.kind != "word"
    ]
    assert blocks == [
        ("equation", True),
        ("figure", True),
        ("equation", False),
        ("code", False),
        ("figure", False),
    ]


def test_a_block_brought_along_keeps_its_own_author(sample, target):
    source = _draft("source", "# Source\n")
    cites = "# Source\n\n## Twins\n\nSee <!-- equationref: lag --> here.\n"
    _write(source, cites, A)
    equation = "<!-- equation: lag -->\n<!-- math -->\n```\ns = r - w\n```\n"
    _write(source, f"{cites}\n## Other\n\n{equation}", B)
    _carry(source, target)
    found = labelled(target, [])
    [creator] = [
        found.labels.agents[who]["skill"]
        for unit, who in zip(found.units, found.labels.authors, strict=True)
        if unit.kind == "equation"
    ]
    assert creator == "draft-reviser"


def test_a_caption_brought_into_the_middle_swaps_no_words_with_the_text_around_it(sample, target):
    source = _draft("source", "# Source\n")
    _figure(source, "one\n")
    cites = "# Source\n\n## Twins\n\nSee <!-- figureref: loop --> here.\n\nThe plant runs.\n"
    _write(source, cites, A)
    _write(source, f"{cites}\n## Other\n\n<!-- figure: figures/loop -->\nThe loop is shown.\n", B)
    _carry(source, target)
    a, b = "survey-writer", "draft-reviser"
    assert _who(target)[4:] == [
        ("Twins", a),
        ("See", a),
        ("here", a),
        ("figures/loop", b),
        *[(word, b) for word in ("The", "loop", "is", "shown")],
        *[(word, a) for word in ("The", "plant", "runs")],
    ]


@pytest.mark.parametrize("cut", [False, True])
def test_words_that_stay_in_the_source_keep_their_authors_after_a_move(sample, target, cut):
    source = _draft("source", "# Source\n")
    refers = " See <!-- equationref: lag -->." if cut else ""
    equation = "<!-- equation: lag -->\n<!-- math -->\n```\ns = r - w\n```\n\n" if cut else ""
    mine = f"# Source\n\nIntro words here.\n\n@The model runs.{refers}\n"
    _write(source, mine.replace("@", ""))
    _write(source, mine.replace("@", f"{equation}The twin updates.\n\n"), A)
    lines = "5-11" if cut else "5-5"
    answers = Answers(on_left_ref="cut")
    before, went = _who(source), 4 if cut else 3
    apply_carry(plan_carry(source, target, Request(blocks=lines, move=True, answers=answers)))
    assert "twin" not in source.read_text(encoding="utf-8")
    assert _who(source) == before[:4] + before[4 + went :]
    assert ("twin", "survey-writer") in _who(target)


def test_a_figure_shown_again_leaves_the_words_after_it_their_authors(sample):
    source, target = _draft("source", "# Source\n"), _draft("target", "# Target\n")
    _figure(source, "one\n")
    _write(source, BLOCKS, A)
    _write(target, "# Target\n\n## Twins\n\n<!-- figure: figures/loop -->\nThe loop.\n", B)
    _carry(source, target, before="Twins", answers=Answers(on_duplicate_figure="keep"))
    assert _who(target)[-3:] == [(word, "draft-reviser") for word in ("Twins", "The", "loop")]


@pytest.mark.parametrize("act", ["carry", "undo"])
def test_a_record_that_cannot_be_written_warns_and_never_refuses(source, target, monkeypatch, act):
    applied = _carry(source, target) if act == "undo" else None

    def full(**_kwargs):
        raise PermissionError("read-only folder")

    monkeypatch.setattr(_carry_labels.tempfile, "TemporaryFile", full)
    before = _files.journal_path(target).read_bytes() if applied else None
    if applied:
        notes = undo_carry(target, applied["carry"])["notes"]
        assert _files.journal_path(target).read_bytes().startswith(before)
    else:
        notes = build_carry(str(source), str(target), "Twins", apply=True)["notes"]
    assert ("## Twins" in target.read_text(encoding="utf-8")) == (act == "carry")
    assert notes == ["[warning] authorship of target.md was not recorded: read-only folder"]


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_record_behind_a_symlink_warns_and_the_carry_goes_ahead(source, target, tmp_path):
    (tmp_path / "far").mkdir()
    _files.folder(target).symlink_to(tmp_path / "far", target_is_directory=True)
    found = build_carry(str(source), str(target), "Twins", apply=True)
    assert "## Twins" in target.read_text(encoding="utf-8")
    assert found["notes"] == [
        "[warning] authorship of target.md was not recorded: authorship/ is a symbolic link"
    ]


def test_a_figure_the_target_first_shows_after_the_carried_text_is_still_labelled(sample):
    source, target = _draft("source", "# Source\n"), _draft("target", "# Target\n")
    _figure(source, "one\n")
    _write(source, BLOCKS, A)
    _write(target, "# Target\n\n## End\n\n<!-- figure: figures/loop -->\nThe loop.\n")
    _carry(source, target, before="End", answers=Answers(on_duplicate_figure="keep"))
    found = labelled(target, [])
    assert not found.unrecorded
    assert len(found.units) == len(found.labels.authors)
    assert ("The", "survey-writer") in _who(target)


def test_a_word_the_carry_rewrites_is_the_persons(sample):
    source, target = _draft("source", "# Source\n"), _draft("target", "# Target {#lag}\n")
    _write(source, "# Source\n\n## Twins {#lag}\n\nalpha\n", A)
    apply_carry(plan_carry(source, target, Request(blocks="3-5")))
    assert _who(target)[-3:] == [
        ("Twins", "survey-writer"),
        ("lag-2", PERSON),
        ("alpha", "survey-writer"),
    ]


def test_a_move_that_leaves_its_block_behind_records_nothing_in_the_source(sample, target):
    source = _draft("source", "# Source\n")
    equation = "<!-- equation: lag -->\n<!-- math -->\n```\ns = r - w\n```\n"
    _write(source, f"# Source\n\n{equation}\nSee <!-- equationref: lag --> here.\n", A)
    before = _files.journal_path(source).read_bytes()
    apply_carry(plan_carry(source, target, Request(blocks="3-7", move=True)))
    assert _files.journal_path(source).read_bytes() == before
    assert "s = r - w" in target.read_text(encoding="utf-8")


def test_a_source_put_back_to_an_earlier_text_gives_its_restored_authors(source, target):
    text = source.read_text(encoding="utf-8")
    _write(source, "# Source\n\n## Twins\n\nother\n", B)
    _write(source, text)
    assert _store.load(source).entries[-1]["kind"] == "restore"
    _carry(source, target)
    assert _who(target) == OWN + CARRIED


@pytest.mark.parametrize("move", [False, True])
def test_undo_gives_each_draft_its_earlier_labels(source, target, move):
    before = _who(source), _who(target)
    applied = _carry(source, target, move=move)
    undone = undo_carry(target, applied["carry"])
    assert (_who(source), _who(target)) == before
    assert _store.load(target).entries[-1]["kind"] == "restore"
    assert not labelled(source, []).unrecorded
    assert undone["notes"] == []


def _crash(*_args):
    raise SystemExit("crashed")


@pytest.mark.parametrize("act", ["carry", "undo"])
@pytest.mark.parametrize("boundary", ["stage", "commit", "check"])
def test_a_crash_leaves_both_text_and_labels_or_neither(source, target, monkeypatch, boundary, act):
    before = _who(source), _who(target)
    applied = _carry(source, target, move=True) if act == "undo" else None
    held = _who(source), _who(target)
    with monkeypatch.context() as patched:
        patched.setattr(_journal._Transaction, "roll_back", lambda self: None)
        if boundary == "commit":
            patched.setattr(_journal, "_placed", _crash)
        else:
            patched.setattr(_journal._Transaction, boundary, _crash)
        with pytest.raises(SystemExit):
            if applied is None:
                _carry(source, target, move=True)
            else:
                undo_carry(target, applied["carry"])
    recover()
    after = ([("Source", PERSON)], OWN + CARRIED) if act == "carry" else before
    assert (_who(source), _who(target)) == (after if boundary == "commit" else held)
    assert not labelled(source, []).unrecorded
    assert not labelled(target, []).unrecorded


def test_nothing_is_recorded_over_a_carry_still_to_be_placed(source, target, monkeypatch):
    with monkeypatch.context() as patched:
        patched.setattr(_journal, "_placed", _crash)
        with pytest.raises(SystemExit):
            _carry(source, target)
    journal = _files.journal_path(target).read_bytes()
    notes = []
    with events.sink(lambda event: notes.append(event["text"])):
        start(target, A)
    assert _files.journal_path(target).read_bytes() == journal
    assert notes == [
        "[warning] authorship of target.md was not recorded: an unfinished carry or Undo "
        "still has it to place"
    ]


def test_a_carry_finishes_an_older_ones_labels_before_its_own(source, target, monkeypatch):
    with monkeypatch.context() as patched:
        patched.setattr(_journal, "_placed", _crash)
        with pytest.raises(SystemExit):
            _carry(source, target)
    with pytest.raises(Conflict, match="changed since the carry was planned"):
        _carry(source, target)
    assert _who(target) == OWN + CARRIED
    _carry(source, target)
    assert _who(target) == OWN + CARRIED + CARRIED


def test_a_failure_to_recover_an_older_carry_writes_nothing(source, target, monkeypatch):
    plan = plan_carry(source, target, Request(section="Twins"))

    def refused(_only):
        raise PermissionError("read-only")

    monkeypatch.setattr(apply, "recover", refused)
    before = tree(config.CONTENT_DIR)
    with pytest.raises(NotWritten, match="read-only"):
        apply_carry(plan)
    assert tree(config.CONTENT_DIR) == before


def test_a_damaged_source_record_warns_and_counts_the_words_as_the_persons(source, target):
    path = _files.journal_path(source)
    entry = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    path.write_text(json.dumps({**entry, "prev": ["gone"]}) + "\n", encoding="utf-8")
    found = build_carry(str(source), str(target), "Twins", apply=True)
    assert "## Twins" in target.read_text(encoding="utf-8")
    assert {who for _, who in _who(target)} == {PERSON}
    assert _guessed(target)[-6:] == [word for word, _ in CARRIED]
    [note] = found["notes"]
    assert note.startswith(
        "[warning] who wrote the text in source.md could not be read, so the carried words "
        "count as the person's: "
    )


def test_a_damaged_target_record_warns_and_the_carry_goes_ahead(source, target):
    path = _files.journal_path(target)
    path.parent.mkdir(parents=True)
    path.write_text('{"v": 9, "kind": "edit"}\n', encoding="utf-8")
    before = path.read_bytes()
    found = build_carry(str(source), str(target), "Twins", apply=True)
    assert found["unplaced"] == []
    assert "## Twins" in target.read_text(encoding="utf-8")
    assert path.read_bytes() == before
    assert "[warning] authorship of target.md was not recorded" in found["notes"][-1]


def test_the_authorship_lock_is_held_until_the_carry_is_placed(source, target, monkeypatch):
    held = []
    real = _journal._Transaction.finish

    def finish_journal(self, outcome):
        held.append(is_held(_files.folder(target) / ".lock"))
        real(self, outcome)

    monkeypatch.setattr(_journal._Transaction, "finish", finish_journal)
    _carry(source, target)
    assert held == [True]
    assert not is_held(_files.folder(target) / ".lock")


def _twice(draft, text):
    """Two people record one text, so the journal has two heads that agree."""
    apart(draft, ("ana", text), ("ben", text))
    draft.write_text(text, encoding="utf-8", newline="\n")


def test_carry_into_two_heads_that_agree(source, target):
    before = "# Target\n\nalpha mine words\n"
    person_step(target)
    _twice(target, before + "\nmore\n")
    with writing_as("cy"):
        done = _carry(source, target)
        merge, carried = journal(target, "cy")
        assert (merge["kind"], len(merge["prev"])) == ("merge", 2)
        assert (carried["kind"], carried["prev"]) == ("edit", [merge["id"]])
        assert carried["carried_from"] == draft_relpath(source)
        assert ("alpha", "survey-writer") in _who(target)

        undo_carry(target, done["carry"])
        assert journal(target, "cy")[-1]["kind"] == "restore"
    assert {who for _, who in _who(target)} == {"person", "ana"}


def test_a_move_out_of_two_heads_that_agree(source, target):
    _twice(source, source.read_text(encoding="utf-8") + "\n## Rest\n\nleft\n")
    with writing_as("cy"):
        _carry(source, target, move=True)

    merge, gone = journal(source, "cy")
    assert (merge["kind"], gone["prev"]) == ("merge", [merge["id"]])
    assert gone["carried_to"] == draft_relpath(target)
    assert _who(source) == [("Source", "person"), ("Rest", "ana"), ("left", "ana")]


def test_carry_out_of_two_heads_keeps_both_names(source, target):
    text = source.read_text(encoding="utf-8")
    apart(source, ("ana", f"{text}\nours\n"), ("ben", f"{text}\ntheirs\n"))
    source.write_text(f"{text}\nours\n\ntheirs\n", encoding="utf-8", newline="\n")
    before = tree(dossier_dir(source) / "authorship")

    _carry(source, target)

    assert tree(dossier_dir(source) / "authorship") == before
    assert {("ours", "ana"), ("theirs", "ben")} <= set(_who(target))
