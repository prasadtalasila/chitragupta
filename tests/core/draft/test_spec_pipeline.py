import os
import shlex

import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier, spec
from chitragupta.core.draft.spec import _commands as spec_commands
from chitragupta.core.draft.spec._read import SpecProblems
from chitragupta.core.draft.unit import _commands as unit_commands
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.verdicts import exit_code
from tests.conftest import (
    ALIGN_SPEC,
    MODEL_UNIT,
    REGISTRY_SPEC,
    accept_unit,
    write_book_spec,
)
from tests.core.draft import book_kit

BOOK_SPEC = REGISTRY_SPEC
BROKEN = "# Book\n\n## Part I\n"


def stops(payload):
    return {stop["id"]: stop["state"] for stop in payload["stops"]}


def detail(payload, stop_id):
    return next(stop["detail"] for stop in payload["stops"] if stop["id"] == stop_id)


def book_tex(book):
    path = config.RENDERED_DIR / book.name / "book.tex"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\\documentclass{book}\n", encoding="utf-8")
    return path


def touch(path, seconds):
    os.utime(path, (seconds, seconds))


def accept_both(book):
    accept_unit(book, "ch-model", MODEL_UNIT)
    accept_unit(book, "ch-data", MODEL_UNIT)


class TestSpecState:
    def test_an_unsigned_spec(self, book):
        assert spec_commands.build_spec_status(str(book))["state"] == "unsigned"

    def test_a_signed_spec(self, signed_book):
        assert spec_commands.build_spec_status(str(signed_book))["state"] == "signed"

    def test_a_changed_spec(self, signed_book):
        path = spec.spec_path(signed_book)
        path.write_text(path.read_text("utf-8").replace("The wiring", "Wiring"), "utf-8")
        payload = spec_commands.build_spec_status(str(signed_book))
        assert payload["state"] == "changed"
        assert exit_code("draft spec status", payload) == 1


class TestUnitKeys:
    def test_each_row_names_its_title_chapter_and_draft(self, signed_book):
        payload = unit_commands.build_unit_status(str(signed_book))
        assert payload["units"][0] == {
            "id": "ch-model",
            "state": "unwritten",
            "fingerprint": "no dossier",
            "title": "The model half",
            "chapter": "ch-model",
            "draft": dossier.draft_relpath(signed_book / "ch-model.md"),
        }

    def test_a_single_section_unit_names_its_chapter(self, isolated_config):
        book = write_book_spec(isolated_config.DRAFTS_DIR / "twins", ALIGN_SPEC)
        payload = unit_commands.build_unit_status(str(book))
        row = next(row for row in payload["units"] if row["id"] == "ch-cost-only")
        assert row["chapter"] == "ch-cost"
        assert payload["chapters"][1] == {
            "id": "ch-cost",
            "title": "What a twin costs",
            "state": "unwritten",
            "units": ["ch-cost-only"],
            "part": "part-1",
            "part_title": "Part I: Foundations",
            "number": "2",
        }

    def test_a_chapter_names_the_part_the_outline_puts_it_under(self, signed_book):
        payload = unit_commands.build_unit_status(str(signed_book))
        assert {(c["id"], c["part"], c["part_title"]) for c in payload["chapters"]} == {
            ("ch-model", "part-foundations", "Part I: Foundations"),
            ("ch-data", "part-foundations", "Part I: Foundations"),
        }

    def test_a_chapters_number_is_the_books(self, isolated_config):
        outline = "# Book\n\n- solutions: none\n\n"
        for title, part, chapters in (
            ("Front matter", "front", ("preface",)),
            ("One", "part-one", ("ch-a",)),
            ("Two", "part-two", ("ch-b",)),
            ("Appendices", "appendices", ("app-a", "app-b")),
        ):
            outline += f"## {title} {{#{part}}}\n\n"
            for each in chapters:
                outline += f"### {each} {{#{each}}}\n\nA brief.\n\n"
        book = config.DRAFTS_DIR / "numbered"
        write_book_spec(book, outline)
        rows = unit_commands.build_unit_status(str(book))["chapters"]
        assert [row["number"] for row in rows] == ["", "1", "2", "A", "B"]

    def test_the_chapters_follow_their_units(self, signed_book):
        accept_unit(signed_book, "ch-model", MODEL_UNIT)
        payload = unit_commands.build_unit_status(str(signed_book))
        assert [(c["id"], c["state"]) for c in payload["chapters"]] == [
            ("ch-model", "accepted"),
            ("ch-data", "unwritten"),
        ]
        (signed_book / "ch-data.md").write_text("# ch-data\n", encoding="utf-8")
        (signed_book / "ch-model.md").write_text("# changed\n", encoding="utf-8")
        payload = unit_commands.build_unit_status(str(signed_book))
        assert [c["state"] for c in payload["chapters"]] == ["stale", "drafted"]

    @pytest.mark.parametrize(
        "states, expected",
        [
            (["accepted", "accepted"], "accepted"),
            (["accepted", "stale: inputs changed"], "stale"),
            (["unwritten", "stale: draft changed since accepted"], "stale"),
            (["unwritten", "unwritten"], "unwritten"),
            (["unwritten", "accepted"], "drafted"),
            (["drafted"], "drafted"),
        ],
    )
    def test_a_chapters_state_from_its_units(self, states, expected):
        assert unit_commands.chapter_state(states) == expected


class TestPipeline:
    def test_an_unsigned_book_waits_at_the_first_sign_off(self, book):
        payload = spec_commands.build_spec_status(str(book), pipeline=True)
        assert payload["view"] == "pipeline"
        assert stops(payload) == {
            "spec": "done",
            "signoff_1": "pending",
            "chapters": "pending",
            "assemble": "blocked",
            "signoff_2": "unrecorded",
        }
        assert payload["current"] == "signoff_1"
        assert detail(payload, "chapters") == "0 / 2"
        assert payload["title"] == "Composable Digital Twins"
        assert payload["book"] == dossier.draft_relpath(book)
        assert [stop["label"] for stop in payload["stops"]] == [
            "Spec",
            "Sign-off 1",
            "Chapters",
            "Assemble",
            "Sign-off 2",
        ]

    def test_a_signed_book_is_current_at_its_chapters(self, signed_book):
        accept_unit(signed_book, "ch-model", MODEL_UNIT)
        payload = spec_commands.build_spec_status(str(signed_book), pipeline=True)
        assert stops(payload)["signoff_1"] == "done"
        assert stops(payload)["chapters"] == "current"
        assert detail(payload, "chapters") == "1 / 2"
        assert payload["current"] == "chapters"

    def test_a_changed_outline_names_the_moved_chapters(self, signed_book):
        path = spec.spec_path(signed_book)
        path.write_text(path.read_text("utf-8").replace("The wiring", "Wiring"), "utf-8")
        payload = spec_commands.build_spec_status(str(signed_book), pipeline=True)
        assert stops(payload)["signoff_1"] == "changed"
        assert detail(payload, "signoff_1") == "Changed since sign-off: ch-data."
        assert payload["current"] == "signoff_1"

    def test_every_unit_accepted_and_no_book_is_ready(self, signed_book):
        accept_both(signed_book)
        payload = spec_commands.build_spec_status(str(signed_book), pipeline=True)
        assert stops(payload)["chapters"] == "done"
        assert stops(payload)["assemble"] == "ready"
        assert payload["current"] == "assemble"

    def test_a_book_whose_last_assembly_did_not_finish_is_not_assembled(self, signed_book):
        accept_both(signed_book)
        tex = book_tex(signed_book)
        for path in [*signed_book.glob("*.md"), *(spec.spec_dir(signed_book) / "units").glob("*")]:
            touch(path, 1_000_000)
        touch(tex, 2_000_000)
        book_kit.context(signed_book).status.end("failed")
        payload = spec_commands.build_spec_status(str(signed_book), pipeline=True)
        assert stops(payload)["assemble"] == "ready"
        assert detail(payload, "assemble") == "The last assembly failed; run it again."
        book_kit.context(signed_book).status.end("done")
        assert (
            stops(spec_commands.build_spec_status(str(signed_book), pipeline=True))["assemble"]
            == "assembled"
        )

    def test_an_assembled_book_leaves_only_the_second_sign_off(self, signed_book):
        accept_both(signed_book)
        tex = book_tex(signed_book)
        for path in [*signed_book.glob("*.md"), *(spec.spec_dir(signed_book) / "units").glob("*")]:
            touch(path, 1_000_000)
        touch(tex, 2_000_000)
        book_kit.context(signed_book).status.end("done")
        payload = spec_commands.build_spec_status(str(signed_book), pipeline=True)
        assert stops(payload)["assemble"] == "assembled"
        assert payload["current"] == "signoff_2"
        assert "not recorded" in detail(payload, "signoff_2").lower()

    def test_a_book_older_than_an_acceptance_is_stale(self, signed_book):
        accept_both(signed_book)
        tex = book_tex(signed_book)
        touch(tex, 1_000_000)
        payload = spec_commands.build_spec_status(str(signed_book), pipeline=True)
        assert stops(payload)["assemble"] == "stale"
        assert "older than" in detail(payload, "assemble")

    def test_a_spec_that_does_not_parse_is_still_drawn(self, book):
        spec.spec_path(book).write_text(BROKEN, encoding="utf-8")
        payload = spec_commands.build_spec_status(str(book), pipeline=True)
        assert stops(payload)["spec"] == "problems"
        assert payload["spec"] is None and payload["units"] is None
        assert payload["title"] is None
        with pytest.raises(SpecProblems) as caught:
            spec_commands.build_spec_status(str(book))
        assert detail(payload, "spec") == str(caught.value)
        assert payload["current"] == "spec"
        assert detail(payload, "chapters") == "0 / 0"

    def test_the_parts_are_the_two_documents(self, signed_book):
        accept_unit(signed_book, "ch-model", MODEL_UNIT)
        payload = spec_commands.build_spec_status(str(signed_book), pipeline=True)
        assert payload["spec"] == spec_commands.build_spec_status(str(signed_book))
        assert payload["units"] == unit_commands.build_unit_status(str(signed_book))
        assert payload["command"].endswith(
            shlex.join(["spec", "status", str(signed_book), "--pipeline", "--json"])
        )
        assert exit_code("draft spec status", payload) == 0

    def test_no_book_is_refused(self, isolated_config):
        with pytest.raises(UsageRefused, match="Give a book path"):
            spec_commands.build_spec_status(None, pipeline=True)


class TestBooks:
    def test_none(self, isolated_config):
        payload = spec_commands.build_spec_status(all_books=True)
        assert (payload["view"], payload["books"]) == ("books", [])
        assert exit_code("draft spec status", payload) == 0

    def test_two_and_a_broken_one(self, isolated_config, signed_book):
        broken = write_book_spec(isolated_config.DRAFTS_DIR / "a-broken", BROKEN)
        other = write_book_spec(isolated_config.DRAFTS_DIR / "topic" / "z-book", REGISTRY_SPEC)
        payload = spec_commands.build_spec_status(all_books=True)
        assert payload["books"] == [
            {"book": dossier.draft_relpath(broken), "title": None, "state": "problems"},
            {
                "book": dossier.draft_relpath(other),
                "title": "Composable Digital Twins",
                "state": "unsigned",
            },
            {
                "book": dossier.draft_relpath(signed_book),
                "title": "Composable Digital Twins",
                "state": "signed",
            },
        ]

    @pytest.mark.parametrize(
        "book, pipeline, message",
        [
            ("x", False, "Give a book path or --all, not both."),
            (None, True, "--pipeline reads one book, not --all."),
        ],
    )
    def test_a_book_or_the_pipeline_with_all_is_refused(
        self, isolated_config, book, pipeline, message
    ):
        with pytest.raises(UsageRefused, match=message):
            spec_commands.build_spec_status(book, pipeline=pipeline, all_books=True)

    def test_neither_a_book_nor_all_is_refused(self, isolated_config):
        with pytest.raises(UsageRefused, match="Give a book path, or --all for every book."):
            spec_commands.build_spec_status(None)
