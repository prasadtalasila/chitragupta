import json

from chitragupta.cli import review as review_main
from chitragupta.cli.review import union as union_cli
from chitragupta.core import review
from chitragupta.core.draft import unit
from chitragupta.core.review import citekey_union
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.core.review.test_review_citekey_union import (  # noqa: F401
    BOOK_SPEC,
    assemble,
    write_record,
)
from tests.kits.review import filed_then


class TestRegistration:
    def test_the_aid_is_in_both_tables(self):
        assert "union" in review.AIDS
        assert "union" in review_main.AIDS


class TestItSaysWhatItCouldNotRead:
    def test_the_text_report_lists_both_kinds_of_coverage_gap(self, book, capsys):
        write_record(book, "ch-model", ["smith_2024"])
        write_record(book, "ch-data", ["jones_2023"])
        assembled = assemble(
            book,
            ["ch-model", "ch-data"],
            beside={"titlepage.tex": "See \\citep{nobody_1999}.\n"},
            unresolved=["appendix.tex"],
        )

        assert union_cli.main([str(assembled)]) == 0
        out = capsys.readouterr().out
        assert "read outside the units: titlepage.tex" in out
        assert "named but not read: appendix.tex" in out
        assert "Cited outside any unit:\n  - nobody_1999" in out


class TestWhatItRefuses:
    def test_a_draft_in_no_book_is_refused(self, isolated_config):
        stray = isolated_config.DRAFTS_DIR / "survey.md"
        stray.parent.mkdir(parents=True, exist_ok=True)
        stray.write_text("A claim [@smith_2024].\n", encoding="utf-8")

        assert union_cli.main([str(stray)]) == 1

    def test_pointing_at_a_unit_rather_than_the_assembly_is_refused(self, book, capsys):
        write_record(book, "ch-model", ["smith_2024"])

        assert union_cli.main([str(unit.draft_path(book, "ch-model"))]) == 1
        assert "ch-model" in capsys.readouterr().err


class TestTheReport:
    def test_json_prints_and_exits_zero(self, book):
        write_record(book, "ch-model", ["smith_2024"])
        write_record(book, "ch-data", ["jones_2023"])
        assembled = assemble(book, ["ch-data"])

        assert union_cli.main([str(assembled), "--json"]) == 0

    def test_the_text_report_names_what_it_did_not_check(self, book, capsys):
        write_record(book, "ch-model", ["smith_2024"])
        assembled = assemble(book, ["ch-model"])

        assert union_cli.main([str(assembled)]) == 0
        out = capsys.readouterr().out
        assert "Not checked:" in out and "ch-data -- unwritten" in out
        assert "not determinable" in out


class TestAnAssemblyUnderRendered:
    def test_a_path_in_no_book_is_refused_rather_than_raising(self, isolated_config, capsys):
        stray = isolated_config.CONTENT_DIR / "stray.tex"
        stray.parent.mkdir(parents=True, exist_ok=True)
        stray.write_text("\\documentclass{book}\n", encoding="utf-8")

        assert union_cli.main([str(stray)]) == 1
        assert "spec" in capsys.readouterr().err.lower()


class TestTheText:
    def test_a_book_with_nothing_lost_says_none_twice(self, book, capsys):
        write_record(book, "ch-model", ["smith_2024"])
        write_record(book, "ch-data", ["jones_2023"])
        assembled = assemble(book, ["ch-model", "ch-data"])
        assert review_main.main(["union", str(assembled)]) == 0
        assert capsys.readouterr().out == (
            f"Citekey union for {assembled}\n"
            "Accepted units included: 2 of 2\n"
            "Citekeys stated outside any unit: 0\n"
            "Lost in assembly: none.\n"
            "Cited outside any unit: none.\n"
        )

    def test_a_lost_citekey_names_the_unit_that_stood_on_it(self, book, capsys):
        write_record(book, "ch-model", ["smith_2024"])
        write_record(book, "ch-data", ["jones_2023"])
        assembled = assemble(book, ["ch-data"])
        assert union_cli.main([str(assembled)]) == 0
        assert "  - smith_2024: stood on by ch-model\n" in capsys.readouterr().out

    def test_json_prints_the_filed_document_then_what_was_written(
        self, book, isolated_config, capsys
    ):
        write_record(book, "ch-model", ["smith_2024"])
        assembled = assemble(book, ["ch-model"])
        assert union_cli.main([str(assembled), "--json", "--write", "--formats", "md"]) == 0
        captured = capsys.readouterr()
        filed = review.report_path(assembled, "union", "json")
        assert filed == isolated_config.REVIEW_DIR / "twins" / "book.union.json"
        written = {"md": str(review.report_path(assembled, "union")), "json": str(filed)}
        assert captured.out == filed_then(filed.read_text(encoding="utf-8"), written=written)
        assert json.loads(captured.out)["aid"] == "union"
        assert "book.union.md" in captured.err

    def test_it_has_a_standalone_parser_too(self):
        assert union_cli.build_parser().parse_args(["book.tex"]).draft == "book.tex"


class TestRenderText:
    def test_it_renders_from_its_payload(self, book, tmp_path, monkeypatch):
        write_record(book, "ch-model", ["smith_2024"])
        assembled = assemble(
            book,
            ["ch-model"],
            beside={"titlepage.tex": "See \\citep{nobody_1999}.\n"},
            unresolved=["appendix.tex"],
        )
        payload = citekey_union.build_union(assembled, formats=["md"], write=True)
        assert_renders_from_its_payload(union_cli.render_text, payload, tmp_path, monkeypatch)

    def test_it_is_what_a_filed_run_prints(self, book, capsys):
        write_record(book, "ch-model", ["smith_2024"])
        write_record(book, "ch-data", ["jones_2023"])
        unit.draft_path(book, "ch-data").write_text("Rewritten.\n", encoding="utf-8")
        assembled = assemble(
            book, ["ch-model"], beside={"titlepage.tex": "See \\citep{nobody_1999}.\n"}
        )
        payload = citekey_union.build_union(assembled, formats=["md"], write=True)
        assert union_cli.main([str(assembled), "--write", "--formats", "md"]) == 0
        assert capsys.readouterr().out == union_cli.render_text(payload)


class TestTextAndJsonAreOneDict:
    def test_the_text_renders_from_the_printed_document(self, book, isolated_config, capsys):
        write_record(book, "ch-model", ["smith_2024"])
        assembled = assemble(book, ["ch-model"])
        argv = [str(assembled), "--write", "--formats", "md"]
        document = assert_same_dict("review union", argv, capsys)
        assert document["verb"] == "review union"
