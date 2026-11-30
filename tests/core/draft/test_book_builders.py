import subprocess

import pytest

from chitragupta.core.draft import registry, spec
from chitragupta.core.draft.citation_gate import CHECKED
from chitragupta.core.draft.registry import RegistryProblems, _commands, _index_command
from chitragupta.core.draft.registry._index_command import build_registry_index
from chitragupta.core.draft.render_output._errors import ConversionError
from chitragupta.core.draft.spec import _align, _commands as spec_commands, _scaffold, _seed
from chitragupta.core.draft.spec._read import SpecProblems
from chitragupta.core.draft.unit import UnitError
from chitragupta.core.draft.unit import _commands as unit_commands
from chitragupta.core.refusals import Conflict, NotFound
from chitragupta.core.verdicts import exit_code
from tests.conftest import (
    MODEL_GLOSSARY,
    MODEL_UNIT,
    REGISTRY_SPEC,
    SPEC_TWO_CHAPTERS,
    accept_unit,
    edit_one_chapter,
    write_spec,
)

BOOK_SPEC = REGISTRY_SPEC

BROKEN = "# Book\n\n## Part I\n"


class TestSpecInit:
    def test_the_spec_leaves_as_an_event_before_the_scaffold_is_copied(
        self, book_dir, emitted, monkeypatch
    ):
        def failing(book, specs):
            raise OSError("disk full")

        monkeypatch.setattr(_scaffold, "scaffold", failing)
        with pytest.raises(OSError):
            spec_commands.build_spec_init(str(book_dir))
        (event,) = emitted
        assert event == {
            "kind": spec_commands.WRITTEN,
            "path": str(spec.spec_path(book_dir)),
            "book": str(book_dir),
        }

    def test_the_payload_names_the_spec_and_the_scaffolded_lines(self, book_dir):
        payload = spec_commands.build_spec_init(str(book_dir), title="Twins", author="A. Author")
        assert payload["path"] == str(spec.spec_path(book_dir))
        assert len(payload["scaffolded"]) == 3
        text = spec.spec_path(book_dir).read_text(encoding="utf-8")
        assert text.startswith("# Twins\n") and "- author: A. Author\n" in text

    def test_an_existing_spec_is_a_conflict(self, book_dir, emitted):
        write_spec(book_dir)
        with pytest.raises(Conflict, match="already exists"):
            spec_commands.build_spec_init(str(book_dir))
        assert emitted == []


class TestSpecProblems:
    @pytest.mark.parametrize(
        "build",
        [
            spec_commands.build_spec_show,
            spec_commands.build_spec_sign,
            spec_commands.build_spec_status,
            _align.build_spec_align,
        ],
    )
    def test_an_outline_that_does_not_parse_raises_every_problem(self, book_dir, build):
        write_spec(book_dir, BROKEN)
        with pytest.raises(SpecProblems) as raised:
            build(str(book_dir))
        problems = spec.parse(BROKEN)["problems"]
        assert raised.value.problems == problems
        assert str(raised.value).splitlines() == [
            *(f"[spec] {problem}" for problem in problems),
            f"{len(problems)} problem(s) in {spec.spec_path(book_dir)}.",
        ]
        assert raised.value.exit_code == 1

    def test_seed_raises_them_before_asking_whether_it_is_signed(self, book_dir):
        write_spec(book_dir, BROKEN)
        with pytest.raises(SpecProblems):
            _seed.build_spec_seed(str(book_dir), genre="textbook-chapter")


class TestSpecShow:
    def test_the_tree_carries_each_units_depth(self, book_dir):
        write_spec(book_dir)
        payload = spec_commands.build_spec_show(str(book_dir))
        assert payload["view"] == "tree" and payload["unit"] is None
        assert [(e["id"], e["depth"]) for e in payload["units"]] == [
            ("part-foundations", 1),
            ("ch-what", 2),
            ("sec-model", 3),
            ("sec-data", 3),
        ]

    def test_one_unit_carries_its_slice_and_whether_the_outline_is_signed(self, book_dir):
        write_spec(book_dir)
        payload = spec_commands.build_spec_show(str(book_dir), unit="sec-model")
        assert payload["view"] == "unit" and payload["units"] == []
        assert payload["unit"]["ancestor_titles"] == [
            "Part I: Foundations",
            "Chapter 1: What a twin is",
        ]
        assert payload["signed_off"] is False

    def test_an_unknown_unit_is_not_found(self, book_dir):
        write_spec(book_dir)
        with pytest.raises(NotFound, match="It holds: part-foundations, ch-what"):
            spec_commands.build_spec_show(str(book_dir), unit="sec-nope")


class TestSpecSign:
    def test_the_signoff_leaves_as_an_event_before_the_year_is_stamped(
        self, book_dir, emitted, monkeypatch
    ):
        def failing(specs):
            raise OSError("read-only")

        write_spec(book_dir)
        monkeypatch.setattr(_scaffold, "stamp_year", failing)
        with pytest.raises(OSError):
            spec_commands.build_spec_sign(str(book_dir))
        (event,) = emitted
        assert event["kind"] == spec_commands.SIGNED
        assert event["breakdown"] == {"part": 1, "chapter": 1, "section": 2}
        assert spec.signoff_path(book_dir).is_file()

    def test_a_generated_page_is_counted_only_when_there_is_one(self):
        outline = {"units": [{"id": "glossary", "kind": "chapter"}]}
        assert spec_commands.breakdown(outline) == {
            "part": 0,
            "chapter": 0,
            "section": 0,
            "generated page": 1,
        }


class TestSpecStatus:
    def test_an_unsigned_outline_records_nothing_and_exits_1(self, book_dir):
        write_spec(book_dir)
        payload = spec_commands.build_spec_status(str(book_dir))
        assert payload["recorded"] is None and payload["chapters"] is None
        assert exit_code("draft spec status", payload) == 1

    def test_a_signed_outline_exits_0(self, book_dir):
        write_spec(book_dir)
        spec_commands.build_spec_sign(str(book_dir))
        payload = spec_commands.build_spec_status(str(book_dir))
        assert payload["recorded"] == payload["digest"]
        assert exit_code("draft spec status", payload) == 0

    def test_a_changed_outline_names_the_chapter_that_moved(self, book_dir):
        write_spec(book_dir, SPEC_TWO_CHAPTERS)
        spec_commands.build_spec_sign(str(book_dir))
        write_spec(book_dir, edit_one_chapter(SPEC_TWO_CHAPTERS))
        payload = spec_commands.build_spec_status(str(book_dir))
        assert payload["chapters"] == {"moved": ["ch-cost"], "gone": []}
        assert exit_code("draft spec status", payload) == 1


class TestSpecAlignAndSeed:
    def test_align_keeps_its_header_off_the_json(self, book_dir):
        write_spec(book_dir)
        payload = _align.build_spec_align(str(book_dir))
        assert payload["spec"] == str(spec.spec_path(book_dir))
        assert set(_align.NOT_YET_PRINTED) == {"spec", "title"}
        assert exit_code("draft spec align", payload) == 1

    def test_seed_refuses_an_unsigned_outline_as_a_conflict(self, book_dir):
        write_spec(book_dir)
        with pytest.raises(Conflict, match="not signed off"):
            _seed.build_spec_seed(str(book_dir), genre="textbook-chapter")

    def test_a_dry_run_seeds_nothing_and_says_so(self, book_dir):
        write_spec(book_dir)
        spec_commands.build_spec_sign(str(book_dir))
        payload = _seed.build_spec_seed(str(book_dir), genre="textbook-chapter", dry_run=True)
        assert payload["dry_run"] is True
        assert payload["chapters"][0]["added"] == ["The model half", "The data half"]


class TestUnit:
    def test_a_contract_carries_its_input_digest(self, signed_book):
        payload = unit_commands.build_unit_contract(str(signed_book), "ch-model", sources=[])
        assert payload["unit"] == "ch-model" and len(payload["input_digest"]) == 12

    def test_the_gate_leaves_as_an_event_before_a_gated_refusal(self, signed_book, emitted):
        (signed_book / "ch-model.md").write_text(
            "# ch-model\n\n## What a model is\n\n## What it leaves out\n\n"
            "Citing @not_in_the_ledger_2030.\n",
            encoding="utf-8",
        )
        with pytest.raises(UnitError, match="the citation gate refuses"):
            unit_commands.build_unit_accept(str(signed_book), "ch-model", sources=[])
        (event,) = emitted
        assert event["kind"] == CHECKED and event["file"]["ok"] is False
        assert not (spec.spec_dir(signed_book) / "units" / "ch-model.json").exists()

    def test_an_accepted_unit_carries_the_gate_and_the_record(self, signed_book, emitted):
        accept_unit(signed_book, "ch-model", MODEL_UNIT)
        (event,) = emitted
        payload = unit_commands.build_unit_accept(str(signed_book), "ch-model", sources=[])
        assert payload["gate"] == event["file"]
        assert payload["path"] == str(spec.spec_dir(signed_book) / "units" / "ch-model.json")

    def test_status_exits_1_until_every_unit_is_accepted(self, signed_book):
        payload = unit_commands.build_unit_status(str(signed_book))
        assert payload["accepted"] == 0 and payload["orphaned"] == []
        assert exit_code("draft unit status", payload) == 1
        assert exit_code("draft unit status", {"units": [], "accepted": 0}) == 0


class TestRegistryBuild:
    def test_the_registries_leave_as_an_event_before_the_index_is_written(
        self, signed_book, emitted, monkeypatch
    ):
        def failing(book, built, target):
            raise OSError("disk full")

        accept_unit(signed_book, "ch-model", MODEL_UNIT, glossary=MODEL_GLOSSARY)
        emitted.clear()
        monkeypatch.setattr(_commands, "write_index", failing)
        with pytest.raises(OSError):
            _commands.build_registry_build(str(signed_book), index="terms.json")
        (event,) = emitted
        assert event["kind"] == _commands.WRITTEN
        assert event["accepted"] == ["ch-model"] and event["skipped"] == ["ch-data"]
        assert len(event["written"]) == 4

    def test_index_problems_are_a_verdict_and_the_pages_still_run(
        self, signed_book, tmp_path, emitted, monkeypatch
    ):
        monkeypatch.setattr(_commands, "markdown_to_latex", lambda texts: list(texts))
        accept_unit(signed_book, "ch-model", MODEL_UNIT, glossary=MODEL_GLOSSARY)
        (spec.spec_dir(signed_book) / "index.toml").write_text(
            '[variants]\nghost = ["x"]\n', encoding="utf-8"
        )
        emitted.clear()
        payload = _commands.build_registry_build(
            str(signed_book),
            index=str(tmp_path / "terms.json"),
            glossary=str(tmp_path / "g.tex"),
        )
        assert payload["index"]["problems"] and payload["index"]["name"] == "terms.json"
        assert payload["pages"] == [
            {"target": str(tmp_path / "g.tex"), "what": "glossary", "written": True}
        ]
        assert [event["kind"] for event in emitted] == [
            _commands.WRITTEN,
            _commands.INDEX_TERMS,
            _commands.PAGE,
        ]
        assert exit_code("draft registry build", payload) == 1

    def test_a_clean_build_exits_0(self, signed_book):
        payload = _commands.build_registry_build(str(signed_book))
        assert payload["index"] is None and payload["pages"] == []
        assert exit_code("draft registry build", payload) == 0

    def test_a_bullet_a_page_cannot_print_is_a_registry_problem(self, signed_book, tmp_path):
        accept_unit(signed_book, "ch-model", "", glossary="- **Residual**: the difference.")
        with pytest.raises(RegistryProblems) as raised:
            _commands.build_registry_build(str(signed_book), glossary=str(tmp_path / "g.tex"))
        assert raised.value.problems[0][0] == "glossary"
        assert str(raised.value).endswith(
            "\n\n  1 glossary bullet(s) or symbol row(s) cannot be printed; no page written."
        )

    @pytest.mark.parametrize(
        "error", [OSError("pandoc"), subprocess.CalledProcessError(1, ["pandoc"])]
    )
    def test_a_failed_conversion_is_a_conversion_error(
        self, signed_book, tmp_path, monkeypatch, error
    ):
        def failing(texts):
            raise error

        monkeypatch.setattr(_commands, "markdown_to_latex", failing)
        accept_unit(signed_book, "ch-model", "", glossary="- **Model** -- a description.")
        with pytest.raises(ConversionError) as raised:
            _commands.build_registry_build(str(signed_book), glossary=str(tmp_path / "g.tex"))
        assert str(raised.value) == str(error)


class TestRegistryIndex:
    def test_a_failed_conversion_is_a_conversion_error(self, signed_book, tmp_path, monkeypatch):
        def failing(idx, units, convert):
            raise OSError("upmendex")

        monkeypatch.setattr(_index_command._index_finish, "finish", failing)
        with pytest.raises(ConversionError, match="upmendex"):
            build_registry_index(str(signed_book), str(tmp_path / "book.idx"))

    def test_problems_are_one_refusal_naming_each(self, signed_book, tmp_path):
        with pytest.raises(RegistryProblems) as raised:
            build_registry_index(str(signed_book), str(tmp_path / "missing.idx"))
        assert all(kind == "index" for kind, _ in raised.value.problems)
        assert str(raised.value).endswith("problem(s); no index written.")


class TestRegistryReads:
    def test_check_carries_the_coverage_and_each_finding(self, signed_book):
        accept_unit(signed_book, "ch-model", "See [nothing](#sec-nowhere).\n")
        payload = _commands.build_registry_check(str(signed_book))
        assert payload["accepted"] == ["ch-model"] and payload["skipped"] == ["ch-data"]
        assert [
            "xref",
            "ch-model points at `sec-nowhere`, which no unit or outline entry defines",
        ] in (payload["findings"])

    def test_an_excerpt_names_the_book_as_given(self, signed_book):
        accept_unit(signed_book, "ch-model", MODEL_UNIT, glossary=MODEL_GLOSSARY)
        payload = _commands.build_registry_excerpt(f"{signed_book}/", "ch-data")
        assert payload["book"] == f"{signed_book}/"
        assert [row["term"] for row in payload["terms"]] == ["digital twin"]
        assert payload["anchors"] == registry.build(signed_book)["anchors"]
