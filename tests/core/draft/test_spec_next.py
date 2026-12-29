import os

import pytest

from chitragupta.core import _file_lock, config
from chitragupta.core.draft import spec
from chitragupta.core.draft.book._types import LOCK, BuiltChapter
from chitragupta.core.draft.spec import _commands as spec_commands
from chitragupta.core.draft.spec._next import BookFacts, out_of_date, stop_nexts
from tests.core.draft import book_kit
from tests.kits.book import accept_unit, MODEL_UNIT, REGISTRY_SPEC

BOOK_SPEC = REGISTRY_SPEC
NEWER = "A chapter or its acceptance changed after the book was built."
MOVED = (
    "The outline or a chapter has changed since it was signed or accepted, so the book no longer "
    "matches them."
)


def chapter(id_, state="accepted", number="1"):
    return {"id": id_, "title": id_.title(), "state": state, "number": number, "units": [id_]}


def units(*chapters):
    return {
        "units": [{"id": each["id"], "title": each["title"]} for each in chapters],
        "chapters": list(chapters),
    }


def outline(state="signed", moved=(), gone=(), part_changed=(), named=True):
    listed = {"moved": list(moved), "gone": list(gone), "part_changed": list(part_changed)}
    return {"state": state, "chapters": listed if named else None}


def run(state="done", *, built=("a",), step=None, number=None, stage=None):
    return {
        "state": state,
        "stopped_at": {"step": step, "message": "m", "stage": stage} if step else None,
        "steps": [{"id": step, "number": number}],
        "chapters": [{"id": each} for each in built],
    }


READY = BookFacts(
    problem=None,
    spec=outline(),
    units=units(chapter("a")),
    assemble="assembled",
    assembly=run(),
    running=False,
    changed_since_run=False,
)
UNWRITTEN = units(chapter("a"), chapter("b", "unwritten", "2"), chapter("c", "stale", "A"))
FAILED = run("failed", step="pdf", number=7)
BLOCKED = run("blocked", step="units", number=1, stage="chapters")


@pytest.mark.parametrize(
    ("changes", "stop", "rule", "stage", "said"),
    [
        (
            {"problem": "bad", "spec": None, "units": None},
            "spec",
            "fix-outline",
            "outline",
            "fix the outline.",
        ),
        ({"spec": outline("unsigned")}, "signoff_1", "sign", "outline", "sign the outline."),
        ({}, "signoff_1", "signed", "chapters", "the outline is signed."),
        (
            {"problem": "bad", "spec": None, "units": None},
            "chapters",
            "sign-first",
            "outline",
            "sign the outline first.",
        ),
        (
            {"spec": outline("changed")},
            "chapters",
            "sign-first",
            "outline",
            "sign the outline first.",
        ),
        ({"units": units()}, "chapters", "no-chapters", "outline", "the outline has no chapters."),
        (
            {"units": units(chapter("a"), chapter("b", "drafted", "2"))},
            "chapters",
            "chapter",
            "chapters",
            "1 chapter waits for you. Start with 2 B, drafted, not accepted.",
        ),
        (
            {"units": UNWRITTEN},
            "chapters",
            "chapter",
            "chapters",
            "2 chapters wait for you. Start with 2 B, not written yet.",
        ),
        ({}, "chapters", "all-accepted", "assemble", "every chapter is accepted."),
        (
            {"spec": outline("unsigned")},
            "assemble",
            "sign-first",
            "outline",
            "sign the outline before assembling.",
        ),
        ({"units": units()}, "assemble", "no-chapters", "outline", "the outline has no chapters."),
        (
            {"units": units(chapter("a", "stale", ""))},
            "assemble",
            "accept-first",
            "chapters",
            "accept every chapter before assembling; A is changed since accepted.",
        ),
        (
            {"assembly": FAILED},
            "assemble",
            "run-failed",
            "assemble",
            "fix what stopped step 7, then assemble again.",
        ),
        (
            {"assembly": BLOCKED},
            "assemble",
            "run-failed",
            "chapters",
            "fix what stopped step 1, then assemble again.",
        ),
        (
            {"assembly": run("interrupted")},
            "assemble",
            "run-unfinished",
            "assemble",
            "the last run did not finish; assemble again.",
        ),
        (
            {"assembly": BLOCKED, "changed_since_run": True},
            "assemble",
            "run-unfinished",
            "assemble",
            "the last run did not finish; assemble again.",
        ),
        ({"assembly": None}, "assemble", "assemble", "assemble", "assemble the book."),
        (
            {"assemble": "ready"},
            "assemble",
            "book-missing",
            "assemble",
            "book.tex is missing; assemble again.",
        ),
        (
            {"assemble": "stale"},
            "assemble",
            "out-of-date",
            "assemble",
            "assemble again; the built book is out of date.",
        ),
        ({}, "assemble", "built", "read", "the book is built."),
        (
            {"assembly": None},
            "signoff_2",
            "assemble",
            "assemble",
            "assemble the book; there is nothing to read yet.",
        ),
        (
            {"assemble": "ready"},
            "signoff_2",
            "book-missing",
            "assemble",
            "book.tex is missing; assemble again.",
        ),
        (
            {"assembly": FAILED},
            "signoff_2",
            "run-unfinished",
            "assemble",
            "the last assembly did not finish.",
        ),
        (
            {"assemble": "blocked"},
            "signoff_2",
            "out-of-date",
            "assemble",
            "assemble again; the built book is out of date.",
        ),
        ({}, "signoff_2", "current", None, "nothing is waiting."),
    ],
)
def test_each_stages_rule_and_sentence(changes, stop, rule, stage, said):
    found = stop_nexts(READY._replace(**changes))[stop]
    assert (found["rule"], found["stage"], found["said"]) == (rule, stage, said)


@pytest.mark.parametrize(
    ("listed", "why"),
    [
        ({"moved": ["a"]}, "A changed"),
        ({"moved": ["a", "b"]}, "A and B changed"),
        ({"moved": ["a", "b", "c"]}, "A, B and C changed"),
        ({"moved": ["page"]}, "page changed"),
        ({"part_changed": ["a", "b"]}, "the part of A and B changed"),
        ({"gone": ["old"]}, "a chapter was removed"),
        ({}, "its text changed outside every chapter"),
        ({"named": False}, "its text changed outside every chapter"),
    ],
)
def test_a_changed_outline_says_what_changed(listed, why):
    facts = READY._replace(spec=outline("changed", **listed), units=UNWRITTEN)
    found = stop_nexts(facts)["signoff_1"]
    assert (found["rule"], found["stage"]) == ("sign-again", "outline")
    assert found["said"] == f"sign the outline again; {why}."


def test_removed_and_part_changed_chapters_are_listed():
    listed = outline("changed", moved=["a"], gone=["x", "y"], part_changed=["b"])
    assert stop_nexts(READY._replace(spec=listed))["signoff_1"]["reasons"] == [
        "No longer in the outline: x, y",
        "Chapters whose part changed: b",
    ]


def test_the_chapter_to_open_is_named():
    nexts = stop_nexts(READY._replace(units=UNWRITTEN))
    assert [nexts["chapters"]["chapter"], nexts["assemble"]["chapter"]] == ["b", "b"]
    assert nexts["signoff_1"]["chapter"] is None


def test_the_outline_stage_has_one_line():
    assert stop_nexts(READY)["spec"] is None
    broken = READY._replace(problem="bad", spec=None, units=None)
    assert stop_nexts(broken)["signoff_1"] is None


@pytest.mark.parametrize(
    ("changes", "reasons"),
    [
        ({}, []),
        ({"assemble": "stale"}, [NEWER]),
        ({"assemble": "blocked"}, [MOVED]),
        (
            {"assemble": "blocked", "problem": "bad", "spec": None, "units": None},
            [MOVED],
        ),
        ({"units": units(chapter("a"), chapter("b"))}, ["Not in the built book: B."]),
        ({"assembly": run(built=()), "assemble": "stale"}, [NEWER, "Not in the built book: A."]),
    ],
)
def test_why_a_book_is_out_of_date(changes, reasons):
    facts = READY._replace(**changes)
    assert out_of_date(facts) == reasons
    if reasons:
        assert stop_nexts(facts)["signoff_2"]["reasons"] == reasons


def nexts(book):
    payload = spec_commands.build_spec_status(str(book), pipeline=True)
    return {stop["id"]: stop["next"] for stop in payload["stops"]}


@pytest.fixture
def finished(signed_book):
    for unit in ("ch-model", "ch-data"):
        accept_unit(signed_book, unit, MODEL_UNIT)
    for path in [*signed_book.glob("*.md"), *(spec.spec_dir(signed_book) / "units").glob("*")]:
        os.utime(path, (1_000_000, 1_000_000))
    folder = config.RENDERED_DIR / signed_book.name
    folder.mkdir(parents=True)
    (folder / "book.tex").write_text("\\documentclass{book}\n", encoding="utf-8")
    return signed_book, folder


class TestOnDisk:
    def test_a_killed_run_did_not_finish(self, finished):
        book, _ = finished
        book_kit.context(book).status.flush()
        found = nexts(book)
        assert found["assemble"]["rule"] == "run-unfinished"
        assert found["signoff_2"]["rule"] == "run-unfinished"

    def test_a_run_under_way_has_no_line(self, finished):
        book, folder = finished
        book_kit.context(book).status.flush()
        with _file_lock.held(folder / LOCK):
            found = nexts(book)
        assert found["assemble"] is None and found["signoff_2"] is None
        assert found["chapters"]["rule"] == "all-accepted"

    def test_a_book_with_no_status_file_is_not_assembled(self, finished):
        book, _ = finished
        payload = spec_commands.build_spec_status(str(book), pipeline=True)
        stop = next(stop for stop in payload["stops"] if stop["id"] == "assemble")
        assert stop["state"] == "ready"
        assert stop["detail"] == "No record of an assembly; run it."
        assert payload["current"] == "assemble"
        found = nexts(book)
        assert [found["assemble"]["rule"], found["signoff_2"]["rule"]] == ["assemble", "assemble"]

    def test_a_built_book_whose_book_tex_is_gone_says_so(self, finished):
        book, folder = finished
        book_kit.context(book).status.end("done")
        (folder / "book.tex").unlink()
        found = nexts(book)
        assert found["assemble"]["said"] == "book.tex is missing; assemble again."
        assert found["signoff_2"]["said"] == "book.tex is missing; assemble again."

    @pytest.mark.parametrize(
        "damage",
        [
            {"state": "odd"},
            {"steps": "none"},
            {"steps": [{"id": "gate"}]},
            {"chapters": ["ch-model"]},
            {"stopped_at": {"step": "gate"}},
            {"stopped_at": {"step": "gone", "message": "m", "stage": None}},
        ],
    )
    def test_a_damaged_status_file_reads_as_none(self, finished, damage):
        book, _ = finished
        status = book_kit.context(book).status
        status.doc.update(damage)
        status.end(status.doc["state"], status.doc["stopped_at"])
        assert nexts(book)["assemble"]["rule"] == "assemble"

    def test_a_chapter_the_book_lacks_puts_it_out_of_date(self, finished):
        book, _ = finished
        status = book_kit.context(book).status
        status.doc["chapters"] = [{**dict.fromkeys(BuiltChapter.__annotations__), "id": "ch-model"}]
        status.end("done")
        found = nexts(book)
        assert found["assemble"]["rule"] == "out-of-date"
        assert found["assemble"]["reasons"] == ["Not in the built book: The data half."]

    def test_a_stopped_run_is_not_blamed_once_a_chapter_changed(self, finished):
        book, folder = finished
        book_kit.context(book).status.end(
            "failed", {"step": "gate", "message": "m", "stage": "chapters"}
        )
        assert nexts(book)["assemble"]["rule"] == "run-failed"
        os.utime(folder / "assemble-status.json", (999_999, 999_999))
        assert nexts(book)["assemble"]["rule"] == "run-unfinished"

    def test_an_unwritten_chapter_is_no_change(self, signed_book):
        book_kit.context(signed_book).status.end(
            "blocked", {"step": "units", "message": "m", "stage": "chapters"}
        )
        assert nexts(signed_book)["assemble"]["rule"] == "accept-first"

    def test_the_probe_creates_no_lock_file(self, finished):
        book, folder = finished
        book_kit.context(book).status.flush()
        nexts(book)
        assert not (folder / LOCK).exists()

    def test_an_outline_that_does_not_parse(self, signed_book):
        spec.spec_path(signed_book).write_text("# Book\n\n## Part I\n", encoding="utf-8")
        found = nexts(signed_book)
        assert found["spec"]["rule"] == "fix-outline"
        assert found["signoff_1"] is None
