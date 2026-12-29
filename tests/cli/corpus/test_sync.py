import json
import logging

import pytest

from chitragupta.core.corpus import (
    bib_reader,
    ledger,
    ledger_upsert,
    pdf_text,
    sync_pool,
    sync_residue,
)
from chitragupta.core.corpus import sync as core_sync
from chitragupta.core import config
from chitragupta.cli.corpus import sync
from chitragupta.core import runlock
from chitragupta.core.corpus import passages
from tests.cli._purity import assert_renders_from_its_payload
from tests.conftest import fake_extract_text_factory, plant_sidecar, run_python, sync_payload

REAL_IS_AVAILABLE = pdf_text.is_available


def write_bib(path, body):
    path.write_text(body, encoding="utf-8")


def drop_noauthor(bib):
    return bib.replace("@misc{noauthor_page_nodate,\n  title = {A Page With No Author},\n}\n\n", "")


@pytest.fixture(autouse=True)
def _pdftotext_present_by_default(monkeypatch):
    monkeypatch.setattr(pdf_text, "is_available", lambda: True)


BASIC_BIB = """
@article{smith_example_2024,
  title = {An Example Paper},
  author = {Smith, Jane},
  year = {2024},
  file = {paper.pdf:paper.pdf:application/pdf},
}

@misc{noauthor_page_nodate,
  title = {A Page With No Author},
}

@article{doe_broken_2023,
  title = {A Paper That Fails to Parse},
  author = {Doe, John},
  year = {2023},
  file = {broken.pdf:broken.pdf:application/pdf},
}
"""


@pytest.fixture
def basic_corpus(isolated_config):
    write_bib(isolated_config.BIB_FILE_PATH, BASIC_BIB)
    bib_dir = isolated_config.BIB_FILE_PATH.parent
    (bib_dir / "paper.pdf").write_bytes(b"%PDF-1.4 good content")
    (bib_dir / "broken.pdf").write_bytes(b"%PDF-1.4 broken content")
    return isolated_config


class TestRun:
    def test_full_run_counts_and_return_code(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(
            pdf_text, "extract_text", fake_extract_text_factory(fail_citekeys={"doe_broken_2023"})
        )
        rc = sync.run()
        out = capsys.readouterr().out

        assert rc == 1  # one failure -> nonzero exit
        assert "1 parsed, 0 unchanged, 1 without a PDF attachment, 1 failed" in out
        assert "parsed  smith_example_2024" in out

        con = ledger.connect()
        try:
            rows = {r["citekey"]: r for r in ledger.all_items(con)}
        finally:
            con.close()
        assert rows["smith_example_2024"]["status"] == "parsed"
        assert rows["noauthor_page_nodate"]["status"] == "no_pdf"
        assert rows["doe_broken_2023"]["status"] == "parse_failed"

    def test_summary_reports_pages_per_second(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        out = capsys.readouterr().out
        assert "page(s) parsed in" in out
        assert "pages/s, 1 worker(s), pdftotext)." in out

    def test_summary_omits_pages_per_second_on_a_no_op_run(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()  # clear

        rc = sync.run()
        out = capsys.readouterr().out
        assert rc == 0
        assert "pages/s" not in out

    def test_warns_when_parsed_text_looks_like_fused_words(
        self, basic_corpus, monkeypatch, capsys, caplog
    ):
        def fused(pdf_path, citekey):
            out_path = config.PARSED_DIR / f"{citekey}.txt"
            config.PARSED_DIR.mkdir(parents=True, exist_ok=True)
            out_path.write_text(" ".join(["isaninputtooranoutputfromafunction"] * 300))
            return out_path

        monkeypatch.setattr(pdf_text, "extract_text", fused)
        sync.run()
        captured = capsys.readouterr()

        assert "losing spaces" in caplog.text
        assert "look like the parser lost word boundaries" in captured.out
        assert "smith_example_2024" in captured.out

    def test_no_quality_warning_for_healthy_text(self, basic_corpus, monkeypatch, capsys, caplog):
        def healthy(pdf_path, citekey):
            out_path = config.PARSED_DIR / f"{citekey}.txt"
            config.PARSED_DIR.mkdir(parents=True, exist_ok=True)
            out_path.write_text(" ".join(["the quick brown fox jumps over a lazy dog"] * 40))
            return out_path

        monkeypatch.setattr(pdf_text, "extract_text", healthy)
        sync.run()
        captured = capsys.readouterr()

        assert "losing spaces" not in caplog.text
        assert "look like the parser lost word boundaries" not in captured.out

    def test_warns_about_missing_author_metadata(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        out = capsys.readouterr().out
        assert "WARNING: 1 item(s) have no author metadata" in out
        assert "noauthor_page_nodate" in out

    def test_warns_about_duplicate_titles(self, isolated_config, monkeypatch, capsys):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            BASIC_BIB
            + """
@misc{smith_example_2024_dup,
  title = {An Example Paper},
  author = {Smith, Jane},
  year = {2024},
}
""",
        )
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        out = capsys.readouterr().out
        assert "WARNING: 1 possible duplicate group(s)" in out
        assert "smith_example_2024" in out
        assert "smith_example_2024_dup" in out

    def test_warns_when_bib_reader_drops_a_malformed_entry(
        self, isolated_config, monkeypatch, capsys
    ):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            BASIC_BIB
            + """
@article{malformed_2024,
  title = {Unbalanced {Braces},
  author = {Roe, Jan},
  year = {2022},
}
""",
        )
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        out = capsys.readouterr().out
        assert "WARNING: bibtexparser parsed 3 entries but" in out
        assert "1 may have been silently dropped" in out

    def test_second_run_is_idempotent_and_skips_unchanged(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()  # clear

        rc = sync.run()
        out = capsys.readouterr().out
        assert rc == 0
        assert "0 parsed, 2 unchanged, 1 without a PDF attachment, 0 failed" in out

    def test_a_deterministic_failure_is_reported_every_run_without_re_parsing(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(
            pdf_text, "extract_text", fake_extract_text_factory(fail_citekeys={"doe_broken_2023"})
        )
        sync.run()
        capsys.readouterr()

        rc = sync.run()
        out = capsys.readouterr().out
        assert rc == 1
        assert "0 parsed, 2 unchanged" in out
        assert "needs attention" in out
        con = ledger.connect()
        try:
            row = {r["citekey"]: r for r in ledger.all_items(con)}["doe_broken_2023"]
        finally:
            con.close()
        assert row["status"] == "parse_failed"

    def test_reparse_recovers_a_document_written_off_as_deterministic(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(
            pdf_text, "extract_text", fake_extract_text_factory(fail_citekeys={"doe_broken_2023"})
        )
        sync.run()
        capsys.readouterr()

        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        assert sync.run(reparse=True) == 0
        con = ledger.connect()
        try:
            row = {r["citekey"]: r for r in ledger.all_items(con)}["doe_broken_2023"]
        finally:
            con.close()
        assert row["status"] == "parsed"

    def test_changed_pdf_bytes_triggers_reparse(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()

        (basic_corpus.BIB_FILE_PATH.parent / "paper.pdf").write_bytes(
            b"%PDF-1.4 NEW content, changed"
        )
        rc = sync.run()
        out = capsys.readouterr().out
        assert rc == 0
        assert "1 parsed, 1 unchanged, 1 without a PDF attachment, 0 failed" in out

    def test_empty_bibliography(self, isolated_config, capsys):
        write_bib(isolated_config.BIB_FILE_PATH, "")
        rc = sync.run()
        out = capsys.readouterr().out
        assert rc == 0
        assert "found 0 bibliographic item(s)" in out
        assert "0 parsed, 0 unchanged, 0 without a PDF attachment, 0 failed" in out

    def test_default_mode_reports_stale_citekey_but_does_not_remove_it(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()

        write_bib(
            basic_corpus.BIB_FILE_PATH,
            BASIC_BIB.replace(
                "@misc{noauthor_page_nodate,\n  title = {A Page With No Author},\n}\n\n", ""
            ),
        )
        rc = sync.run()
        out = capsys.readouterr().out

        assert rc == 0
        assert "stale   noauthor_page_nodate" in out
        assert "1 stale (not removed)" in out
        assert "Review the 1 stale item(s) above" in out
        assert "--remove-stale to delete them" in out
        assert "pruned" not in out
        con = ledger.connect()
        try:
            known = ledger.known_citekeys(con)
        finally:
            con.close()
        assert known == {"smith_example_2024", "noauthor_page_nodate", "doe_broken_2023"}

    def test_a_stale_citekey_is_said_to_fail_the_gate_on_stderr_only(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()
        write_bib(
            basic_corpus.BIB_FILE_PATH,
            BASIC_BIB.replace(
                "@misc{noauthor_page_nodate,\n  title = {A Page With No Author},\n}\n\n", ""
            ),
        )
        sync.run()
        captured = capsys.readouterr()

        assert "draft gate" not in captured.out
        assert "`chitragupta draft gate` fails a draft citing any of the 1 stale" in captured.err
        payload = core_sync.build_sync(on_event=lambda _event: None)
        assert any("draft gate" in note for note in payload["notes"])

    def test_remove_stale_flag_deletes_the_stale_citekey(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()

        write_bib(
            basic_corpus.BIB_FILE_PATH,
            BASIC_BIB.replace(
                "@misc{noauthor_page_nodate,\n  title = {A Page With No Author},\n}\n\n", ""
            ),
        )
        rc = sync.run(remove_stale=True)
        out = capsys.readouterr().out

        assert rc == 0
        assert "pruned  noauthor_page_nodate" in out
        assert "1 pruned" in out
        con = ledger.connect()
        try:
            known = ledger.known_citekeys(con)
        finally:
            con.close()
        assert "noauthor_page_nodate" not in known
        assert known == {"smith_example_2024", "doe_broken_2023"}

    def test_no_removed_citekeys_prunes_nothing(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()

        rc = sync.run(remove_stale=True)
        out = capsys.readouterr().out
        assert rc == 0
        assert "0 pruned" in out
        assert "  pruned  " not in out

    def test_no_removed_citekeys_reports_nothing_stale_in_default_mode(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()

        rc = sync.run()
        out = capsys.readouterr().out
        assert rc == 0
        assert "0 stale (not removed)" in out
        assert "  stale   " not in out

    def test_default_mode_names_the_artefacts_that_still_reference_the_citekey(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()
        evidence = basic_corpus.DOSSIERS_DIR / "dt" / "survey" / "evidence.md"
        evidence.parent.mkdir(parents=True)
        evidence.write_text("## `noauthor_page_nodate`\n\nQuoted evidence.\n", encoding="utf-8")
        before = evidence.read_bytes()

        write_bib(basic_corpus.BIB_FILE_PATH, drop_noauthor(BASIC_BIB))
        rc = sync.run()
        out = capsys.readouterr().out

        assert rc == 0
        assert "Checking what else still references the 1 stale citekey(s)" in out
        assert "Reported, not repaired" in out
        assert "mention(s)" not in out
        assert "Drafts and dossiers citing these: chitragupta draft dossier status --all" in out
        from chitragupta.core.draft.dossier import _drift

        report = _drift.drift(evidence.parent)
        assert "noauthor_page_nodate" in report.missing
        assert evidence.read_bytes() == before

    def test_remove_stale_reports_the_residue_before_it_prunes(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()
        graph = basic_corpus.TOPIC_GRAPH_PATH
        graph.write_text(
            '{"edges_overlap": [{"shared": ["noauthor_page_nodate", "smith_example_2024"]}]}',
            encoding="utf-8",
        )

        write_bib(basic_corpus.BIB_FILE_PATH, drop_noauthor(BASIC_BIB))
        rc = sync.run(remove_stale=True)
        out = capsys.readouterr().out

        assert rc == 0
        assert out.index("topic graph      1 edge(s)") < out.index("pruned  noauthor_page_nodate")
        assert json.loads(graph.read_text(encoding="utf-8"))["edges_overlap"][0]["shared"] == [
            "noauthor_page_nodate",
            "smith_example_2024",
        ]

    def test_a_stale_citekey_with_no_residue_says_so(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()

        write_bib(basic_corpus.BIB_FILE_PATH, drop_noauthor(BASIC_BIB))
        sync.run()
        out = capsys.readouterr().out

        assert "noauthor_page_nodate: no other artefact references it" in out
        assert "Review the 1 stale item(s) above" in out
        assert "--remove-stale to delete them" in out

    def test_a_clean_run_pays_neither_the_scan_nor_the_noise(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()
        monkeypatch.setattr(
            sync_residue, "scan", lambda _keys: pytest.fail("scanned with nothing stale")
        )

        sync.run()
        assert "Checking what else still references" not in capsys.readouterr().out

    def test_the_zero_reference_refusal_is_not_buried_under_a_residue_report(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()
        monkeypatch.setattr(
            sync_residue, "scan", lambda _keys: pytest.fail("scanned before the refusal")
        )

        write_bib(basic_corpus.BIB_FILE_PATH, "")
        with pytest.raises(ledger.PruneRefused):
            sync.run(remove_stale=True)

    def test_bib_yielding_zero_refs_warns_instead_of_suggesting_remove_stale(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()

        write_bib(basic_corpus.BIB_FILE_PATH, "")
        rc = sync.run()
        out = capsys.readouterr().out

        assert rc == core_sync.EXIT_BIB_INTEGRITY
        assert "SUSPICIOUS" in out
        assert "3 ledger item(s)" in out
        assert "Review the" not in out
        assert "re-run with --remove-stale" not in out
        assert "3 stale (not removed)" in out
        con = ledger.connect()
        try:
            known = ledger.known_citekeys(con)
        finally:
            con.close()
        assert known == {"smith_example_2024", "noauthor_page_nodate", "doe_broken_2023"}

    def test_remove_stale_refuses_to_wipe_a_populated_ledger_on_zero_refs(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()

        write_bib(basic_corpus.BIB_FILE_PATH, "")
        with pytest.raises(ledger.PruneRefused, match="Refusing to prune"):
            sync.run(remove_stale=True)

        con = ledger.connect()
        try:
            known = ledger.known_citekeys(con)
        finally:
            con.close()
        assert known == {"smith_example_2024", "noauthor_page_nodate", "doe_broken_2023"}

    def test_main_reports_the_remove_stale_refusal_instead_of_a_traceback(
        self, basic_corpus, monkeypatch, capsys
    ):
        from chitragupta.core.corpus import logging_setup

        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        monkeypatch.setattr(logging_setup, "configure", lambda: None)
        sync.run()
        capsys.readouterr()

        write_bib(basic_corpus.BIB_FILE_PATH, "")
        rc = sync.main(["--remove-stale"])
        err = capsys.readouterr().err

        assert rc == 1
        assert "Refusing to prune" in err

    def test_no_pdf_breakdown_distinguishes_the_failure_reasons(
        self, isolated_config, monkeypatch, capsys
    ):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@misc{no_file_field_2024,
  title = {No File Field At All},
}

@article{pdf_gone_2024,
  title = {PDF Path No Longer Exists},
  author = {Smith, Jane},
  year = {2024},
  file = {paper.pdf:paper.pdf:application/pdf},
}

@article{html_only_2024,
  title = {Only An HTML Snapshot},
  author = {Doe, John},
  year = {2024},
  file = {page.html:page.html:text/html},
}

@article{malformed_2024,
  title = {Malformed File Field},
  author = {Roe, Jan},
  year = {2024},
  file = {just-a-filename-no-colons},
}
""",
        )
        html = isolated_config.BIB_FILE_PATH.parent / "page.html"
        html.write_text("<html></html>")

        rc = sync.run()
        out = capsys.readouterr().out

        assert rc == core_sync.EXIT_BIB_INTEGRITY
        assert "4 without a PDF attachment" in out
        assert "no-pdf  no_file_field_2024: no file field in bib entry" in out
        assert "no-pdf  pdf_gone_2024: PDF path no longer exists on disk" in out
        assert "no-pdf  html_only_2024: non-PDF attachment only (e.g. an HTML snapshot)" in out
        assert "no-pdf  malformed_2024: malformed file field" in out
        assert (
            "no-PDF breakdown: 1 no file field in bib entry, "
            "1 PDF path no longer exists on disk, "
            "1 non-PDF attachment only (e.g. an HTML snapshot), "
            "1 malformed file field (couldn't parse mime/path)"
        ) in out

    def test_only_a_gone_pdf_makes_the_run_nonzero(self, isolated_config, capsys):
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@misc{no_file_field_2024,
  title = {No File Field At All},
}

@article{html_only_2024,
  title = {Only An HTML Snapshot},
  author = {Doe, John},
  year = {2024},
  file = {page.html:page.html:text/html},
}

@article{malformed_2024,
  title = {Malformed File Field},
  author = {Roe, Jan},
  year = {2024},
  file = {just-a-filename-no-colons},
}
""",
        )
        (isolated_config.BIB_FILE_PATH.parent / "page.html").write_text("<html></html>")

        rc = sync.run()

        assert rc == 0
        assert "3 without a PDF attachment" in capsys.readouterr().out

    def test_a_pdf_that_vanishes_after_the_bib_was_read_reports_as_gone(
        self, isolated_config, monkeypatch, capsys
    ):
        pdf = isolated_config.BIB_FILE_PATH.parent / "paper.pdf"
        pdf.write_bytes(b"%PDF-1.4\n")
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@article{vanishing_paper_2024,
  title = {A Paper Whose File Vanishes Mid-Run},
  author = {Smith, Jane},
  year = {2024},
  file = {paper.pdf:paper.pdf:application/pdf},
}
""",
        )

        def gone(path):
            raise FileNotFoundError(2, "No such file or directory", path)

        monkeypatch.setattr(ledger_upsert, "_stat_pdf", gone)

        rc = sync.run()
        out = capsys.readouterr().out

        assert "0 unchanged" in out  # the miscount this closes
        assert "1 without a PDF attachment" in out
        assert "no-pdf  vanishing_paper_2024: PDF path no longer exists on disk" in out
        assert "no-PDF breakdown: 1 PDF path no longer exists on disk" in out
        assert rc == core_sync.EXIT_BIB_INTEGRITY

    def test_an_unreadable_pdf_is_not_reported_as_a_missing_one(
        self, isolated_config, monkeypatch, capsys
    ):
        pdf = isolated_config.BIB_FILE_PATH.parent / "paper.pdf"
        pdf.write_bytes(b"%PDF-1.4\n")
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@article{unreadable_paper_2024,
  title = {A Paper This Host Cannot Open},
  author = {Smith, Jane},
  year = {2024},
  file = {paper.pdf:paper.pdf:application/pdf},
}
""",
        )

        def denied(path):
            raise PermissionError(13, "Permission denied", path)

        monkeypatch.setattr(ledger_upsert, "_stat_pdf", denied)

        rc = sync.run()
        out = capsys.readouterr().out

        assert "could not be read" in out
        assert "no longer exists on disk" not in out
        assert rc == core_sync.EXIT_BIB_INTEGRITY

    def test_a_path_component_that_is_not_a_directory_reads_as_gone(
        self, isolated_config, monkeypatch, capsys
    ):
        pdf = isolated_config.BIB_FILE_PATH.parent / "paper.pdf"
        pdf.write_bytes(b"%PDF-1.4\n")
        write_bib(
            isolated_config.BIB_FILE_PATH,
            """
@article{not_a_dir_2024,
  title = {A Paper Behind A File Pretending To Be A Directory},
  author = {Smith, Jane},
  year = {2024},
  file = {paper.pdf:paper.pdf:application/pdf},
}
""",
        )

        def not_a_dir(path):
            raise NotADirectoryError(20, "Not a directory", path)

        monkeypatch.setattr(ledger_upsert, "_stat_pdf", not_a_dir)

        assert sync.run() == core_sync.EXIT_BIB_INTEGRITY
        assert (
            "no-pdf  not_a_dir_2024: PDF path no longer exists on disk" in capsys.readouterr().out
        )

    def test_no_pdf_breakdown_omitted_when_everything_resolves(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        write_bib(
            basic_corpus.BIB_FILE_PATH,
            BASIC_BIB.replace(
                "@misc{noauthor_page_nodate,\n  title = {A Page With No Author},\n}\n\n", ""
            ),
        )
        sync.run()
        out = capsys.readouterr().out
        assert "no-PDF breakdown" not in out

    def test_missing_pdftotext_is_reported_not_raised(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(pdf_text, "is_available", lambda: False)
        rc = sync.run()
        out = capsys.readouterr().out

        assert rc == 1  # items needed parsing but couldn't -- not a silent success
        assert "WARNING: 'pdftotext' not found on PATH" in out
        assert "2 skipped (pdftotext unavailable)" in out
        con = ledger.connect()
        try:
            rows = {r["citekey"]: r for r in ledger.all_items(con)}
        finally:
            con.close()
        assert rows["smith_example_2024"]["status"] == "discovered"
        assert rows["doe_broken_2023"]["status"] == "discovered"

    def test_missing_pdftotext_with_nothing_needing_parse_is_a_clean_run(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()

        monkeypatch.setattr(pdf_text, "is_available", lambda: False)
        rc = sync.run()
        out = capsys.readouterr().out

        assert rc == 0  # nothing actually needed pdftotext this run
        assert "WARNING: 'pdftotext' not found on PATH" in out
        assert "0 skipped (pdftotext unavailable)" not in out
        assert "skipped (pdftotext unavailable)" not in out

    def test_missing_binary_raised_mid_run_is_reported_not_crashed(
        self, basic_corpus, monkeypatch, capsys
    ):
        def raise_missing_binary(pdf_path, citekey):
            raise pdf_text.MissingBinary("pdftotext vanished mid-run")

        monkeypatch.setattr(pdf_text, "extract_text", raise_missing_binary)
        rc = sync.run()
        out = capsys.readouterr().out

        assert rc == 1
        assert "2 skipped (pdftotext unavailable)" in out
        con = ledger.connect()
        try:
            rows = {r["citekey"]: r for r in ledger.all_items(con)}
        finally:
            con.close()
        assert rows["smith_example_2024"]["status"] == "discovered"


class TestExitCodesAreDistinguishable:
    def test_a_parse_failure_outranks_a_bibliography_problem(
        self, basic_corpus, monkeypatch, capsys
    ):
        write_bib(
            basic_corpus.BIB_FILE_PATH,
            """
@article{gone_2024,
  title = {A paper whose PDF is not there},
  file = {missing.pdf:missing.pdf:application/pdf},
}
@article{boom_2024,
  title = {A paper whose parse explodes},
  file = {paper.pdf:paper.pdf:application/pdf},
}
""",
        )

        def explode(job):
            raise RuntimeError("boom")

        monkeypatch.setattr(pdf_text, "extract_one", explode)
        rc = sync.run()
        out = capsys.readouterr().out

        assert "no longer exists on disk" in out  # the bib problem is real
        assert "1 failed" in out  # and so is the parse failure
        assert rc == core_sync.EXIT_PARSE_FAILURE


class TestCliEntrypoint:
    def test_remove_stale_flag_is_registered(self, isolated_config):
        result = run_python("-m", "chitragupta.corpus", "sync", "--help")
        assert result.returncode == 0
        assert "--remove-stale" in result.stdout

    def test_unknown_flag_is_rejected(self, isolated_config):
        result = run_python("-m", "chitragupta.corpus", "sync", "--bogus-flag")
        assert result.returncode == 2
        assert "unrecognized arguments" in result.stderr


class TestTheRemovedDirectInvocation:
    def test_it_names_the_replacement_on_stderr(self, capsys):
        assert sync.refuse_direct_invocation() == sync.EXIT_COMMAND_REMOVED
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "chitragupta corpus sync" in captured.err

    def test_its_exit_code_is_none_of_the_ones_sync_publishes(self):
        assert sync.EXIT_COMMAND_REMOVED not in (
            0,
            core_sync.EXIT_PARSE_FAILURE,
            runlock.EXIT_ALREADY_RUNNING,
            core_sync.EXIT_BIB_INTEGRITY,
        )


DUPLICATED_BIB = BASIC_BIB.replace(
    "@misc{noauthor_page_nodate,",
    "@article{smith_example_2024,\n  title = {A Different Paper},\n  year = {2020},\n}\n\n"
    "@misc{noauthor_page_nodate,",
)


class TestDuplicatedCitekey:
    def _synced_then_duplicated(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()
        write_bib(basic_corpus.BIB_FILE_PATH, DUPLICATED_BIB)

    def _row(self, citekey):
        con = ledger.connect()
        try:
            return {r["citekey"]: r for r in ledger.all_items(con)}.get(citekey)
        finally:
            con.close()

    def test_default_run_warns_upserts_neither_and_exits_bib_integrity(
        self, basic_corpus, monkeypatch, capsys
    ):
        self._synced_then_duplicated(basic_corpus, monkeypatch, capsys)
        rc = sync.run()
        out = capsys.readouterr().out

        assert rc == core_sync.EXIT_BIB_INTEGRITY
        assert "smith_example_2024" in out and "2 entries" in out
        assert "stale   smith_example_2024" not in out
        assert "0 stale (not removed)" in out
        assert self._row("smith_example_2024")["title"] == "An Example Paper"

    def test_remove_stale_does_not_prune_the_duplicated_key(
        self, basic_corpus, monkeypatch, capsys
    ):
        self._synced_then_duplicated(basic_corpus, monkeypatch, capsys)
        rc = sync.run(remove_stale=True)
        out = capsys.readouterr().out

        assert rc == core_sync.EXIT_BIB_INTEGRITY
        assert "pruned  smith_example_2024" not in out
        assert self._row("smith_example_2024")["title"] == "An Example Paper"

    def test_remove_stale_still_prunes_a_genuinely_removed_row(
        self, basic_corpus, monkeypatch, capsys
    ):
        self._synced_then_duplicated(basic_corpus, monkeypatch, capsys)
        write_bib(basic_corpus.BIB_FILE_PATH, drop_noauthor(DUPLICATED_BIB))
        rc = sync.run(remove_stale=True)
        out = capsys.readouterr().out

        assert rc == core_sync.EXIT_BIB_INTEGRITY
        assert "pruned  noauthor_page_nodate" in out
        assert "Refusing to prune" not in out
        assert "1 pruned" in out
        assert "1 citekey shared by more than one entry" in out
        assert self._row("smith_example_2024")["title"] == "An Example Paper"

    def test_a_bib_of_only_duplicates_is_not_suspicious(self, basic_corpus, monkeypatch, capsys):
        self._synced_then_duplicated(basic_corpus, monkeypatch, capsys)
        write_bib(basic_corpus.BIB_FILE_PATH, DUPLICATED_BIB.split("@misc", 1)[0])
        rc = sync.run()
        out = capsys.readouterr().out

        assert rc == core_sync.EXIT_BIB_INTEGRITY
        assert "SUSPICIOUS" not in out

    def test_a_parse_failure_still_wins_over_it(self, basic_corpus, monkeypatch, capsys):
        write_bib(basic_corpus.BIB_FILE_PATH, DUPLICATED_BIB)
        monkeypatch.setattr(
            pdf_text, "extract_text", fake_extract_text_factory(fail_citekeys={"doe_broken_2023"})
        )
        assert sync.run() == core_sync.EXIT_PARSE_FAILURE


class TestLossyBibRead:
    UNBALANCED = "@article{bad_2023,\n  title = {Unbalanced {Braces},\n  year = {2023},\n}\n"
    UNFILENAMEABLE = "@article{smith/2024,\n  title = {Slash},\n  year = {2024},\n}\n"

    def _synced_then(self, extra, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()
        write_bib(basic_corpus.BIB_FILE_PATH, drop_noauthor(BASIC_BIB) + extra)

    def _known(self):
        con = ledger.connect()
        try:
            return ledger.known_citekeys(con)
        finally:
            con.close()

    @pytest.mark.parametrize(
        "extra, problem",
        [
            (UNBALANCED, "1 entry dropped unparsed by bibtexparser"),
            ("  " + UNBALANCED.replace("\n", "\n  "), "1 entry dropped unparsed by bibtexparser"),
            (UNFILENAMEABLE, "1 citekey skipped as unusable as a filename"),
        ],
        ids=["unbalanced", "indented-unbalanced", "unfilenameable"],
    )
    def test_remove_stale_refuses_reports_and_exits_bib_integrity(
        self, extra, problem, basic_corpus, monkeypatch, capsys
    ):
        self._synced_then(extra, basic_corpus, monkeypatch, capsys)
        rc = sync.run(remove_stale=True)
        out = capsys.readouterr().out

        assert rc == core_sync.EXIT_BIB_INTEGRITY
        assert "noauthor_page_nodate" in self._known()
        assert "pruned  noauthor_page_nodate" not in out
        assert "stale   noauthor_page_nodate" in out
        assert "Refusing to prune" in out
        assert "1 stale (not removed)" in out
        assert problem in out
        assert "re-run with --remove-stale to delete" not in out

    def test_remove_stale_refuses_after_a_bom_prefixed_dropped_entry(
        self, basic_corpus, monkeypatch, capsys
    ):
        self._synced_then("", basic_corpus, monkeypatch, capsys)
        write_bib(basic_corpus.BIB_FILE_PATH, "﻿" + self.UNBALANCED + drop_noauthor(BASIC_BIB))
        rc = sync.run(remove_stale=True)
        out = capsys.readouterr().out

        assert rc == core_sync.EXIT_BIB_INTEGRITY
        assert "noauthor_page_nodate" in self._known()
        assert "Refusing to prune" in out
        assert "1 entry dropped unparsed by bibtexparser" in out

    def test_a_case_only_pair_is_skipped_kept_and_blocks_the_prune(
        self, basic_corpus, monkeypatch, capsys
    ):
        clash = "@article{Smith_example_2024,\n  title = {Case},\n  year = {2024},\n}\n"
        self._synced_then(clash, basic_corpus, monkeypatch, capsys)
        rc = sync.run(remove_stale=True)
        out = capsys.readouterr().out

        assert rc == core_sync.EXIT_BIB_INTEGRITY
        assert {"smith_example_2024", "noauthor_page_nodate"} <= self._known()
        assert "Smith_example_2024" not in self._known()
        assert "stale   smith_example_2024" not in out
        assert "Refusing to prune" in out
        assert "2 citekeys skipped as unusable as a filename" in out
        assert "differs only in letter case from 'Smith_example_2024'" in out

    LATEX_KEY = '@article{na\\"ive_2024,\n  title = {Accent},\n  year = {2024},\n}\n'

    def test_a_new_project_gets_no_row_for_a_decoded_citekey(
        self, basic_corpus, monkeypatch, capsys
    ):
        write_bib(basic_corpus.BIB_FILE_PATH, BASIC_BIB + self.LATEX_KEY)
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        rc = sync.run()
        out = capsys.readouterr().out

        assert rc == core_sync.EXIT_BIB_INTEGRITY
        assert self._known() == {"smith_example_2024", "noauthor_page_nodate", "doe_broken_2023"}
        assert "skipping citekey 'na\\\\\"ive_2024'" in out
        assert "stored this entry as 'naïve_2024'" in out

    def test_the_row_an_earlier_version_stored_survives_remove_stale(
        self, basic_corpus, monkeypatch, capsys
    ):
        self._synced_then("", basic_corpus, monkeypatch, capsys)
        write_bib(basic_corpus.BIB_FILE_PATH, BASIC_BIB + self.LATEX_KEY.replace('na\\"i', "naï"))
        sync.run()
        capsys.readouterr()
        write_bib(basic_corpus.BIB_FILE_PATH, BASIC_BIB + self.LATEX_KEY)
        rc = sync.run(remove_stale=True)
        out = capsys.readouterr().out

        assert rc == core_sync.EXIT_BIB_INTEGRITY
        assert "naïve_2024" in self._known()
        assert "stale   naïve_2024" not in out
        assert "pruned" not in out

    @pytest.mark.parametrize("extra", [UNBALANCED, UNFILENAMEABLE])
    def test_default_run_exits_bib_integrity(self, extra, basic_corpus, monkeypatch, capsys):
        self._synced_then(extra, basic_corpus, monkeypatch, capsys)
        rc = sync.run()
        out = capsys.readouterr().out

        assert rc == core_sync.EXIT_BIB_INTEGRITY
        assert "Refusing to prune" not in out
        assert "stale   noauthor_page_nodate" in out

    def test_an_ignored_entry_type_neither_exits_3_nor_blocks_the_prune(
        self, basic_corpus, monkeypatch, capsys
    ):
        software = "@software{tool_2024,\n  title = {A Tool},\n  year = {2024},\n}\n"
        self._synced_then(software, basic_corpus, monkeypatch, capsys)
        rc = sync.run(remove_stale=True)
        out = capsys.readouterr().out

        assert rc == 0
        assert "pruned  noauthor_page_nodate" in out
        assert "Refusing to prune" not in out
        assert "dropped" not in out
        assert "WARNING" not in out
        assert "tool_2024" not in self._known()

    def test_a_row_whose_entry_became_an_ignored_type_reads_as_stale(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()
        write_bib(
            basic_corpus.BIB_FILE_PATH,
            BASIC_BIB.replace("@misc{noauthor_page_nodate", "@software{noauthor_page_nodate"),
        )
        rc = sync.run(remove_stale=True)
        out = capsys.readouterr().out

        assert rc == 0
        assert "pruned  noauthor_page_nodate" in out
        assert "noauthor_page_nodate" not in self._known()

    def test_nothing_stale_prints_no_refusal(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()
        write_bib(basic_corpus.BIB_FILE_PATH, BASIC_BIB + self.UNBALANCED)
        rc = sync.run(remove_stale=True)
        out = capsys.readouterr().out

        assert rc == core_sync.EXIT_BIB_INTEGRITY
        assert "Refusing to prune" not in out
        assert "0 stale (not removed)" in out


MANY_BIB = "".join(
    f"""
@article{{doc_{i}_2024,
  title = {{Paper {i}}},
  author = {{Author, A}},
  year = {{2024}},
  file = {{p{i}.pdf:p{i}.pdf:application/pdf}},
}}
"""
    for i in range(6)
)


@pytest.fixture
def many_corpus(isolated_config):
    write_bib(isolated_config.BIB_FILE_PATH, MANY_BIB)
    bib_dir = isolated_config.BIB_FILE_PATH.parent
    for i in range(6):
        (bib_dir / f"p{i}.pdf").write_bytes(b"%PDF" + b"x" * (100 * i))
    return isolated_config


def _recording_executor(submitted, pools):
    from concurrent.futures import ThreadPoolExecutor

    class RecordingExecutor(ThreadPoolExecutor):
        def submit(self, fn, job, *args, **kwargs):
            submitted.append(job[1])  # (pdf_path, citekey, threads)
            return super().submit(fn, job, *args, **kwargs)

    return lambda workers: pools.track(RecordingExecutor(max_workers=workers))


def fake_extract_one_factory(record=None, fail_citekeys=()):
    def fake_extract_one(job):
        pdf_path, citekey, threads = job
        if record is not None:
            record.append((citekey, threads))
        if citekey in fail_citekeys:
            return citekey, None, pdf_text.ExtractionError(f"{citekey}: bad PDF")
        config.PARSED_DIR.mkdir(parents=True, exist_ok=True)
        out_path = config.PARSED_DIR / f"{citekey}.txt"
        out_path.write_text(f"extracted text for {citekey}")
        return citekey, str(out_path), None

    return fake_extract_one


class TestWorkerCount:
    def test_default_of_one_never_builds_a_pool(self, many_corpus, monkeypatch):
        monkeypatch.setattr(config, "PARSER_WORKERS", 1)
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())

        def refuse(workers):
            raise AssertionError(f"built a pool of {workers} for a serial run")

        monkeypatch.setattr(sync_pool, "_executor_for", refuse)
        assert sync.run() == 0

    def test_oversized_request_is_clamped_and_warned(
        self, many_corpus, monkeypatch, thread_executor, caplog
    ):
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(config, "PARSER_WORKERS", 64)
        monkeypatch.setattr(pdf_text._sizing, "allowed_cpus", lambda: 8)
        monkeypatch.setattr(pdf_text, "extract_one", fake_extract_one_factory())
        monkeypatch.setattr(sync_pool, "_executor_for", thread_executor)

        sync.run()
        assert "[parser].workers=64" in caplog.text
        assert "using 2" in caplog.text


class TestParallelParsing:
    @pytest.fixture(autouse=True)
    def _four_workers(self, monkeypatch, thread_executor):
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(config, "PARSER_WORKERS", 4)
        monkeypatch.setattr(pdf_text._sizing, "allowed_cpus", lambda: 48)
        monkeypatch.setattr(sync_pool, "_executor_for", thread_executor)

    def test_every_document_is_parsed_and_recorded(self, many_corpus, monkeypatch, capsys):
        monkeypatch.setattr(pdf_text, "extract_one", fake_extract_one_factory())
        rc = sync.run()

        assert rc == 0
        assert "6 parsed" in capsys.readouterr().out
        con = ledger.connect()
        try:
            rows = {r["citekey"]: r for r in ledger.all_items(con)}
        finally:
            con.close()
        assert all(rows[f"doc_{i}_2024"]["status"] == "parsed" for i in range(6))

    def test_reporting_order_follows_the_bib_not_completion_order(
        self, many_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(pdf_text, "extract_one", fake_extract_one_factory())
        sync.run()
        printed = [
            ln.split()[-1]
            for ln in capsys.readouterr().out.splitlines()
            if ln.startswith("  parsed  ")
        ]
        assert printed == [f"doc_{i}_2024" for i in range(6)]

    def test_largest_pdf_is_submitted_first(self, many_corpus, monkeypatch, thread_executor):
        submitted = []
        monkeypatch.setattr(pdf_text, "extract_one", fake_extract_one_factory())
        monkeypatch.setattr(
            sync_pool, "_executor_for", _recording_executor(submitted, thread_executor)
        )
        sync.run()
        assert submitted == [f"doc_{i}_2024" for i in reversed(range(6))]

    def test_one_bad_pdf_does_not_take_down_the_others(self, many_corpus, monkeypatch, capsys):
        monkeypatch.setattr(
            pdf_text, "extract_one", fake_extract_one_factory(fail_citekeys={"doc_3_2024"})
        )
        rc = sync.run()
        captured = capsys.readouterr()
        out = captured.out

        assert rc == 1
        assert "5 parsed" in out
        assert "1 failed" in out
        con = ledger.connect()
        try:
            rows = {r["citekey"]: r for r in ledger.all_items(con)}
        finally:
            con.close()
        assert rows["doc_3_2024"]["status"] == "parse_failed"
        assert rows["doc_2_2024"]["status"] == "parsed"

    def test_each_worker_is_told_its_thread_budget(self, many_corpus, monkeypatch):
        record = []
        monkeypatch.setattr(pdf_text, "extract_one", fake_extract_one_factory(record=record))
        sync.run()
        assert {threads for _, threads in record} == {pdf_text.docling_threads(4)}

    def test_work_finished_before_the_pool_died_is_not_thrown_away(
        self, many_corpus, monkeypatch, capsys
    ):
        from concurrent.futures.process import BrokenProcessPool

        done = fake_extract_one_factory()

        def die_on_the_biggest(job):
            _, citekey, _ = job
            if citekey == "doc_5_2024":
                raise BrokenProcessPool("a worker died")
            return done(job)

        monkeypatch.setattr(pdf_text, "extract_one", die_on_the_biggest)
        rc = sync.run()
        out = capsys.readouterr().out

        assert rc == 1
        assert "5 parsed" in out
        assert "1 failed" in out
        con = ledger.connect()
        try:
            rows = {r["citekey"]: r for r in ledger.all_items(con)}
        finally:
            con.close()
        assert rows["doc_5_2024"]["status"] == "parse_failed"
        assert all(rows[f"doc_{i}_2024"]["status"] == "parsed" for i in range(5))

    def test_a_pool_already_broken_at_submit_time_is_handled_too(
        self, many_corpus, monkeypatch, capsys, caplog
    ):
        from concurrent.futures.process import BrokenProcessPool

        class DeadExecutor:
            def submit(self, *args, **kwargs):
                raise BrokenProcessPool("pool was already dead")

            def shutdown(self, *args, **kwargs):
                pass

        monkeypatch.setattr(sync_pool, "_executor_for", lambda workers: DeadExecutor())
        rc = sync.run()
        captured = capsys.readouterr()

        assert rc == 1
        assert "6 failed" in captured.out
        assert "worker" in caplog.text.lower()

    def test_a_dead_pool_fails_the_documents_not_the_run(
        self, many_corpus, monkeypatch, capsys, caplog
    ):
        from concurrent.futures.process import BrokenProcessPool

        def explode(job):
            raise BrokenProcessPool("a worker died")

        monkeypatch.setattr(pdf_text, "extract_one", explode)
        rc = sync.run()
        captured = capsys.readouterr()

        assert rc == 1
        assert "6 failed" in captured.out
        assert "worker" in caplog.text.lower()


class TestPoolPrestart:
    def test_the_forkserver_is_started_before_the_bibliography_is_read(
        self, basic_corpus, monkeypatch
    ):
        order = []
        monkeypatch.setattr(pdf_text, "prestart_pool", lambda: order.append("prestart"))
        real_read = bib_reader.read_library

        def watched_read(*args, **kwargs):
            order.append("read_library")
            return real_read(*args, **kwargs)

        monkeypatch.setattr(bib_reader, "read_library", watched_read)
        sync.run()

        assert order == ["prestart", "read_library"]


class TestInterrupt:
    @pytest.fixture(autouse=True)
    def _pool(self, monkeypatch, thread_executor):
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(config, "PARSER_WORKERS", 4)
        monkeypatch.setattr(pdf_text._sizing, "allowed_cpus", lambda: 48)
        monkeypatch.setattr(sync_pool, "_executor_for", thread_executor)

    def test_pending_work_is_cancelled_not_drained(
        self, many_corpus, monkeypatch, thread_executor, capsys
    ):
        recorded = []

        def recording_executor(workers):
            inner = thread_executor(workers)
            real_shutdown = inner.shutdown

            def shutdown(*args, **kwargs):
                recorded.append(kwargs)
                return real_shutdown(*args, **kwargs)

            inner.shutdown = shutdown
            return inner

        monkeypatch.setattr(sync_pool, "_executor_for", recording_executor)
        monkeypatch.setattr(
            pdf_text, "extract_one", lambda job: (_ for _ in ()).throw(KeyboardInterrupt)
        )
        with pytest.raises(KeyboardInterrupt):
            sync.run()

        assert any(k.get("cancel_futures") for k in recorded), recorded
        assert all(k.get("wait") is False for k in recorded), recorded

    def test_interrupt_says_what_it_did(self, many_corpus, monkeypatch, caplog):
        def interrupt_immediately(job):
            raise KeyboardInterrupt

        monkeypatch.setattr(pdf_text, "extract_one", interrupt_immediately)
        with pytest.raises(KeyboardInterrupt):
            sync.run()
        assert "interrupted" in caplog.text.lower()


class TestProgressReporting:
    @pytest.fixture(autouse=True)
    def _pool(self, monkeypatch, thread_executor):
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(config, "PARSER_WORKERS", 4)
        monkeypatch.setattr(pdf_text._sizing, "allowed_cpus", lambda: 48)
        monkeypatch.setattr(sync_pool, "_executor_for", thread_executor)

    def test_each_completion_is_reported_as_it_lands(self, many_corpus, monkeypatch, caplog):
        caplog.set_level(logging.INFO)
        monkeypatch.setattr(pdf_text, "extract_one", fake_extract_one_factory())
        sync.run()
        assert "[1/6]" in caplog.text
        assert "[6/6]" in caplog.text

    def test_stdout_stays_in_bibliography_order(self, many_corpus, monkeypatch, capsys):
        monkeypatch.setattr(pdf_text, "extract_one", fake_extract_one_factory())
        sync.run()
        printed = [
            ln.split()[-1]
            for ln in capsys.readouterr().out.splitlines()
            if ln.startswith("  parsed  ")
        ]
        assert printed == [f"doc_{i}_2024" for i in range(6)]


class TestStallWatchdog:
    @pytest.fixture(autouse=True)
    def _pool(self, monkeypatch, thread_executor):
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(config, "PARSER_WORKERS", 4)
        monkeypatch.setattr(pdf_text._sizing, "allowed_cpus", lambda: 48)
        monkeypatch.setattr(sync_pool, "_executor_for", thread_executor)

    def test_a_stalled_pool_is_abandoned_and_its_documents_reported(
        self, many_corpus, monkeypatch, capsys, caplog
    ):
        import threading

        blocked = threading.Event()
        monkeypatch.setattr(config, "PARSER_STALL_TIMEOUT", 0.3)
        monkeypatch.setattr(
            pdf_text, "extract_one", lambda job: blocked.wait(30) or fake_extract_one_factory()(job)
        )
        try:
            rc = sync.run()
        finally:
            blocked.set()

        captured = capsys.readouterr()
        assert rc == 1
        assert "6 failed" in captured.out
        assert "no document finished" in caplog.text.lower()
        assert any("WARNING" in r.getMessage() for r in caplog.records)

    def test_progress_resets_the_clock(self, many_corpus, monkeypatch, capsys):
        import time

        monkeypatch.setattr(config, "PARSER_STALL_TIMEOUT", 3.0)

        def slow_but_steady(job):
            time.sleep(0.2)
            return fake_extract_one_factory()(job)

        monkeypatch.setattr(pdf_text, "extract_one", slow_but_steady)
        assert sync.run() == 0
        assert "6 parsed" in capsys.readouterr().out

    def test_it_can_be_switched_off(self, many_corpus, monkeypatch, capsys):
        monkeypatch.setattr(config, "PARSER_STALL_TIMEOUT", None)
        monkeypatch.setattr(pdf_text, "extract_one", fake_extract_one_factory())
        assert sync.run() == 0

    def test_a_stall_terminates_the_workers(self, many_corpus, monkeypatch, capsys):
        import threading

        blocked = threading.Event()
        killed = []
        monkeypatch.setattr(config, "PARSER_STALL_TIMEOUT", 0.3)
        monkeypatch.setattr(pdf_text._stall, "terminate_workers", lambda ex: killed.append(ex))
        monkeypatch.setattr(pdf_text, "extract_one", lambda job: blocked.wait(30))
        try:
            sync.run()
        finally:
            blocked.set()
        assert killed, "workers were left running after the stall"

    def test_terminate_workers_runs_before_shutdown_clears_the_processes(
        self, many_corpus, monkeypatch, thread_executor
    ):
        import threading
        from concurrent.futures import ThreadPoolExecutor

        class _FakeProcess:
            def __init__(self):
                self.terminated = False

            def terminate(self):
                self.terminated = True

            def join(self, timeout=None):
                pass

            def is_alive(self):
                return False

            def kill(self):
                pass

        class _ProcessLikeExecutor(ThreadPoolExecutor):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs)
                self._processes = {0: _FakeProcess(), 1: _FakeProcess()}

            def shutdown(self, wait=True, *, cancel_futures=False):
                super().shutdown(wait=wait, cancel_futures=cancel_futures)
                self._processes = None

        saved_processes = {}

        def factory(workers):
            executor = thread_executor.track(_ProcessLikeExecutor(max_workers=workers))
            saved_processes["processes"] = dict(executor._processes)
            return executor

        blocked = threading.Event()
        monkeypatch.setattr(config, "PARSER_STALL_TIMEOUT", 0.3)
        monkeypatch.setattr(sync_pool, "_executor_for", factory)
        monkeypatch.setattr(pdf_text, "extract_one", lambda job: blocked.wait(30))
        try:
            sync.run()
        finally:
            blocked.set()

        assert all(p.terminated for p in saved_processes["processes"].values()), (
            "terminate_workers ran after shutdown() had already cleared "
            "executor._processes, so nothing was actually signalled (issue #698)"
        )

    def test_a_stall_cancels_jobs_that_never_started(
        self, many_corpus, monkeypatch, thread_executor
    ):
        import threading

        started = []
        executors = []
        blocked = threading.Event()
        monkeypatch.setattr(config, "PARSER_STALL_TIMEOUT", 0.3)

        def factory(workers):
            executors.append(thread_executor(workers))
            return executors[-1]

        monkeypatch.setattr(sync_pool, "_executor_for", factory)

        def fake(job):
            started.append(job[1])
            blocked.wait(30)
            return fake_extract_one_factory()(job)

        monkeypatch.setattr(pdf_text, "extract_one", fake)
        try:
            sync.run()
            at_stall = list(started)
        finally:
            blocked.set()
            # shutdown(wait=True) joins every worker deterministically; a sleep
            # was a race. The fixture's teardown join is too late for this assert.
            for executor in executors:
                executor.shutdown(wait=True)
        assert not any(t.is_alive() for ex in executors for t in ex._threads)

        assert len(at_stall) < 6, "nothing was left queued when the run gave up -- test is vacuous"
        assert started == at_stall, (
            f"job(s) started after the stall was already reported: {started[len(at_stall) :]}"
        )

    def test_a_stalled_document_is_not_blamed_on_a_dead_worker(
        self, many_corpus, monkeypatch, caplog
    ):
        import threading

        blocked = threading.Event()
        monkeypatch.setattr(config, "PARSER_STALL_TIMEOUT", 0.3)
        monkeypatch.setattr(pdf_text, "extract_one", lambda job: blocked.wait(30))
        try:
            sync.run()
        finally:
            blocked.set()
        assert "gave up waiting" in caplog.text
        assert "worker died" not in caplog.text


class TestReparse:
    def test_reparse_re_extracts_everything(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        capsys.readouterr()

        assert sync.run() == 0
        assert "0 parsed, 2 unchanged" in capsys.readouterr().out

        sync.run(reparse=True)
        assert "2 parsed, 0 unchanged" in capsys.readouterr().out

    @staticmethod
    def _parsed_rows():
        con = ledger.connect()
        try:
            return {
                row["citekey"]: (row["status"], row["parsed_path"])
                for row in ledger.all_items(con)
                if row["status"] != "no_pdf"
            }
        finally:
            con.close()

    def test_reparse_without_a_parser_demotes_nothing_and_exits_1(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        before = self._parsed_rows()
        capsys.readouterr()
        monkeypatch.setattr(pdf_text, "is_available", lambda: False)

        rc = sync.run(reparse=True)
        out = capsys.readouterr().out

        assert rc == core_sync.EXIT_PARSE_FAILURE
        assert self._parsed_rows() == before
        assert {status for status, _path in before.values()} == {"parsed"}
        assert "--reparse re-extracted nothing; parsed text is kept" in out
        assert "2 skipped (pdftotext unavailable)" in out

    def test_reparse_with_docling_missing_takes_the_same_path(
        self, basic_corpus, monkeypatch, capsys
    ):
        import importlib.util

        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        sync.run()
        for citekey in self._parsed_rows():
            plant_sidecar(citekey, [], docling=False)
        before = self._parsed_rows()
        capsys.readouterr()
        real_find_spec = importlib.util.find_spec
        monkeypatch.setattr(
            importlib.util,
            "find_spec",
            lambda name, *rest: None if name == "docling" else real_find_spec(name, *rest),
        )
        monkeypatch.setattr(pdf_text, "is_available", REAL_IS_AVAILABLE)
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(config, "PARSER_WORKERS", 1)

        rc = sync.run(reparse=True)
        out = capsys.readouterr().out

        assert rc == core_sync.EXIT_PARSE_FAILURE
        assert self._parsed_rows() == before
        assert "--reparse re-extracted nothing; parsed text is kept" in out
        assert "2 skipped (docling unavailable)" in out

    def test_a_plain_run_without_a_parser_says_nothing_about_reparse(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(pdf_text, "is_available", lambda: False)
        sync.run()
        assert "--reparse" not in capsys.readouterr().out

    def test_reparse_is_registered_on_the_cli(self, isolated_config):

        out = run_python("-m", "chitragupta.corpus", "sync", "--help").stdout
        assert "--reparse" in out


class TestFailureReporting:
    def test_a_backend_failure_is_deterministic_and_not_retried(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(
            pdf_text, "extract_text", fake_extract_text_factory(fail_citekeys={"doe_broken_2023"})
        )
        assert sync.run() == 1
        capsys.readouterr()

        assert sync.run() == 1  # still reported...
        out = capsys.readouterr().out
        assert "0 parsed" in out  # ...but not re-parsed
        assert "needs attention" in out

    def test_a_worker_death_is_transient_and_is_retried(
        self, many_corpus, monkeypatch, thread_executor, capsys
    ):
        from concurrent.futures.process import BrokenProcessPool

        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(config, "PARSER_WORKERS", 4)
        monkeypatch.setattr(pdf_text._sizing, "allowed_cpus", lambda: 48)
        monkeypatch.setattr(sync_pool, "_executor_for", thread_executor)
        monkeypatch.setattr(
            pdf_text,
            "extract_one",
            lambda job: (_ for _ in ()).throw(BrokenProcessPool("worker died")),
        )
        assert sync.run() == 1
        capsys.readouterr()

        monkeypatch.setattr(config, "PARSER_WORKERS", 1)
        monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text_factory())
        assert sync.run() == 0
        assert "6 parsed" in capsys.readouterr().out

    @pytest.mark.parametrize("workers", [1, 4])
    def test_one_documents_write_failure_keeps_the_rest_of_the_batch(
        self, many_corpus, monkeypatch, thread_executor, capsys, workers
    ):
        def extractor(pdf_path, out_path, threads=None):
            out_path.write_text(f"extracted text for {out_path.stem}")
            return []  # a reading-order backend, so the sidecar is written

        real_write_sidecar = passages.write_sidecar

        def write_sidecar(citekey, records):
            if citekey == "doc_3_2024":
                raise OSError(28, "No space left on device")
            return real_write_sidecar(citekey, records)

        monkeypatch.setitem(pdf_text._EXTRACTORS, "pdftotext", extractor)
        monkeypatch.setattr(passages, "write_sidecar", write_sidecar)
        monkeypatch.setattr(config, "PARSER_WORKERS", workers)
        monkeypatch.setattr(pdf_text._sizing, "allowed_cpus", lambda: 48)
        monkeypatch.setattr(sync_pool, "_executor_for", thread_executor)

        assert sync.run() == 1
        out = capsys.readouterr().out
        assert "5 parsed" in out
        assert "will be retried next run" in out
        con = ledger.connect()
        try:
            rows = {r["citekey"]: r for r in ledger.all_items(con)}
        finally:
            con.close()
        assert rows["doc_3_2024"]["status"] == "parse_failed"
        assert rows["doc_3_2024"]["failure_kind"] == "transient"
        assert {k for k, r in rows.items() if r["status"] == "parsed"} == {
            f"doc_{i}_2024" for i in range(6) if i != 3
        }

    def test_a_torn_sidecar_is_repaired_by_the_next_sync(self, many_corpus, monkeypatch, capsys):
        def extractor(pdf_path, out_path, threads=None):
            out_path.write_text(f"extracted text for {out_path.stem}")
            return [{"text": "A reading-ordered paragraph.", "label": "text", "page": 1}]

        monkeypatch.setitem(pdf_text._EXTRACTORS, "pdftotext", extractor)
        monkeypatch.setattr(config, "PARSER_WORKERS", 1)
        assert sync.run() == 0
        capsys.readouterr()
        sidecar = passages.sidecar_path("doc_3_2024")
        sidecar.write_bytes(sidecar.read_bytes()[:20])

        assert sync.run() == 0
        assert "1 parsed" in capsys.readouterr().out
        assert passages.sidecar_state(sidecar) == "ok"
        assert passages.corpus_passages("doc_3_2024")[0].text == "A reading-ordered paragraph."

    def test_the_summary_separates_the_two_kinds(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(
            pdf_text, "extract_text", fake_extract_text_factory(fail_citekeys={"doe_broken_2023"})
        )
        sync.run()
        out = capsys.readouterr().out
        assert "1 failed" in out
        assert "needs attention" in out


def timing_out_extract_text_factory(timeout_citekeys):
    parse = fake_extract_text_factory()

    def fake_extract_text(pdf_path, citekey):
        if citekey in timeout_citekeys:
            error = pdf_text.ExtractionError(f"{citekey} exceeded the timeout")
            error.timed_out = True
            raise error
        return parse(pdf_path, citekey)

    return fake_extract_text


class TestTimeoutReporting:
    def test_the_summary_names_the_documents_that_timed_out(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(config, "PARSER_DOCUMENT_TIMEOUT", 90.0)
        monkeypatch.setattr(
            pdf_text,
            "extract_text",
            timing_out_extract_text_factory({"doe_broken_2023"}),
        )
        assert sync.run() == 1
        out = capsys.readouterr().out

        assert "1 document(s) hit the 90.0s [parser].document_timeout" in out
        assert "doe_broken_2023" in out
        assert "--reparse" in out

    def test_the_summary_stops_giving_the_advice_that_does_not_apply(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(config, "PARSER_DOCUMENT_TIMEOUT", 90.0)
        monkeypatch.setattr(
            pdf_text,
            "extract_text",
            timing_out_extract_text_factory({"doe_broken_2023"}),
        )
        sync.run()
        out = capsys.readouterr().out
        assert "needs attention" in out  # still says what the state is...
        assert "fix or remove the PDF" not in out  # ...but not the wrong fix
        assert "see the WARNING below for the fix" in out

    def test_the_usual_advice_survives_when_nothing_timed_out(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(
            pdf_text, "extract_text", fake_extract_text_factory(fail_citekeys={"doe_broken_2023"})
        )
        sync.run()
        assert "fix or remove the PDF" in capsys.readouterr().out

    def test_a_corpus_wide_timeout_stays_one_readable_line(
        self, isolated_config, monkeypatch, capsys
    ):
        entries = "".join(
            f"""
@article{{doc_{i}_2024,
  title = {{Document {i}}},
  author = {{Roe, Jan}},
  year = {{2024}},
  file = {{p{i}.pdf:p{i}.pdf:application/pdf}},
}}
"""
            for i in range(14)
        )
        write_bib(isolated_config.BIB_FILE_PATH, entries)
        for i in range(14):
            (isolated_config.BIB_FILE_PATH.parent / f"p{i}.pdf").write_bytes(b"%PDF")
        monkeypatch.setattr(config, "PARSER_DOCUMENT_TIMEOUT", 5.0)
        monkeypatch.setattr(
            pdf_text,
            "extract_text",
            timing_out_extract_text_factory({f"doc_{i}_2024" for i in range(14)}),
        )
        sync.run()
        out = capsys.readouterr().out

        assert "14 document(s) hit the 5.0s" in out
        assert "(+4 more)" in out
        line = next(ln for ln in out.splitlines() if "hit the 5.0s" in ln)
        assert line.count("doc_") == 10

    @pytest.mark.parametrize(
        "parser, workers, named",
        [("docling", 4, True), ("docling", 1, False), ("pdftotext", 4, False)],
    )
    def test_the_page_limit_is_named_only_where_pdfs_are_split(self, parser, workers, named):
        payload = {"document_timeout": 90.0, "parser": parser, "workers": workers}
        assert ("stall_timeout" in sync._limit(payload)) is named

    def test_with_no_document_timeout_the_page_limit_is_named(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(config, "PARSER_DOCUMENT_TIMEOUT", None)
        monkeypatch.setattr(
            pdf_text, "extract_text", timing_out_extract_text_factory({"doe_broken_2023"})
        )
        sync.run()
        out = capsys.readouterr().out
        assert "hit the page limit for a long PDF, a quarter of [parser].stall_timeout, and" in out
        assert "None" not in out

    def test_an_ordinary_failure_produces_no_timeout_line(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(
            pdf_text, "extract_text", fake_extract_text_factory(fail_citekeys={"doe_broken_2023"})
        )
        sync.run()
        assert "[parser].document_timeout" not in capsys.readouterr().out

    def test_a_timeout_is_still_counted_as_a_deterministic_failure(
        self, basic_corpus, monkeypatch, capsys
    ):
        monkeypatch.setattr(config, "PARSER_DOCUMENT_TIMEOUT", 90.0)
        monkeypatch.setattr(
            pdf_text,
            "extract_text",
            timing_out_extract_text_factory({"doe_broken_2023"}),
        )
        assert sync.run() == 1
        capsys.readouterr()

        assert sync.run() == 1
        out = capsys.readouterr().out
        assert "0 parsed" in out
        assert "needs attention" in out

    def test_every_timed_out_document_is_named(self, basic_corpus, monkeypatch, capsys):
        monkeypatch.setattr(config, "PARSER_DOCUMENT_TIMEOUT", 5.0)
        monkeypatch.setattr(
            pdf_text,
            "extract_text",
            timing_out_extract_text_factory({"doe_broken_2023", "smith_example_2024"}),
        )
        sync.run()
        out = capsys.readouterr().out
        assert "2 document(s) hit the 5.0s" in out
        assert "doe_broken_2023" in out
        assert "smith_example_2024" in out

    def test_a_timeout_from_a_pool_worker_is_reported_too(
        self, many_corpus, monkeypatch, thread_executor, capsys
    ):
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(config, "PARSER_WORKERS", 4)
        monkeypatch.setattr(config, "PARSER_DOCUMENT_TIMEOUT", 30.0)
        monkeypatch.setattr(pdf_text._sizing, "allowed_cpus", lambda: 48)
        monkeypatch.setattr(sync_pool, "_executor_for", thread_executor)

        def timing_out_extract_one(job):
            _pdf_path, citekey, _threads = job
            error = pdf_text.ExtractionError("out of time")
            error.timed_out = True
            return citekey, None, error

        monkeypatch.setattr(pdf_text, "extract_one", timing_out_extract_one)
        assert sync.run() == 1
        out = capsys.readouterr().out
        assert "6 document(s) hit the 30.0s [parser].document_timeout" in out


class TestStallWarning:
    @pytest.fixture(autouse=True)
    def _pool(self, monkeypatch, thread_executor):
        monkeypatch.setattr(config, "PARSER", "docling")
        monkeypatch.setattr(config, "PARSER_WORKERS", 4)
        monkeypatch.setattr(pdf_text._sizing, "allowed_cpus", lambda: 48)
        monkeypatch.setattr(sync_pool, "_executor_for", thread_executor)

    def test_it_warns_at_half_time_before_killing(self, many_corpus, monkeypatch, caplog):
        import threading

        blocked = threading.Event()
        monkeypatch.setattr(config, "PARSER_STALL_TIMEOUT", 0.4)
        monkeypatch.setattr(pdf_text, "extract_one", lambda job: blocked.wait(30))
        try:
            sync.run()
        finally:
            blocked.set()
        text = caplog.text
        assert "no completions in" in text.lower()
        assert "stall_timeout" in text
        assert text.index("no completions in") < text.index("giving up on the")
        assert any("WARNING" in r.getMessage() for r in caplog.records)

    def test_no_warning_when_nothing_stalls(self, many_corpus, monkeypatch, capsys):
        monkeypatch.setattr(config, "PARSER_STALL_TIMEOUT", 30.0)
        monkeypatch.setattr(pdf_text, "extract_one", fake_extract_one_factory())
        sync.run()
        assert "no completions in" not in capsys.readouterr().err.lower()


class TestTheRenderer:
    @pytest.mark.parametrize(
        ("event", "line"),
        [
            (
                {"kind": "bib_reading", "path": "/p/bib.bib"},
                "Reading bibliography from /p/bib.bib ...",
            ),
            ({"kind": "bib_found", "count": 3}, "  found 3 bibliographic item(s)"),
            (
                {"kind": "parsing", "count": 6, "workers": 4},
                "  parsing 6 document(s) with 4 workers",
            ),
            ({"kind": "parsed", "citekey": "a_{x}_2024"}, "  parsed  a_{x}_2024"),
            (
                {"kind": "no_pdf", "citekey": "b_2024", "detail": "no file"},
                "  no-pdf  b_2024: no file",
            ),
            ({"kind": "stale", "citekey": "c_2024", "detail": "(gone)"}, "  stale   c_2024 (gone)"),
            (
                {"kind": "pruned", "citekey": "d_2024", "detail": "(gone)"},
                "  pruned  d_2024 (gone)",
            ),
            ({"kind": "notice", "channel": "report", "text": "  WARNING: x"}, "  WARNING: x"),
        ],
    )
    def test_each_progress_event_is_its_stdout_line(self, capsys, event, line):
        sync.render_event(event)
        assert capsys.readouterr() == (f"{line}\n", "")

    def test_a_note_and_an_interrupt_go_to_stderr(self, capsys):
        sync.render_event({"kind": "notice", "channel": "note", "text": "  WARNING refusing x"})
        sync.render_event({"kind": "interrupted", "detail": "1/2 document(s) parsed"})
        out, err = capsys.readouterr()
        assert out == ""
        assert err.startswith("  WARNING refusing x\n\n  interrupted -- 1/2")

    def test_the_tail_renders_from_the_payload_alone(self, basic_corpus, monkeypatch, tmp_path):
        monkeypatch.setattr(
            pdf_text, "extract_text", fake_extract_text_factory(fail_citekeys={"doe_broken_2023"})
        )
        payload = core_sync.build_sync()
        assert_renders_from_its_payload(sync.render_text, payload, tmp_path, monkeypatch)

    def test_every_branch_of_the_tail_renders_from_the_payload_alone(self, tmp_path, monkeypatch):
        payload = sync_payload(
            parsed=2,
            total_pages=10,
            parse_elapsed=4.0,
            timed_out=[f"t{i}_2024" for i in range(12)],
            low_quality=["q_2024"],
            no_pdf_reasons={bib_reader.PDF_NO_FILE_FIELD: 1, bib_reader.PDF_PATH_GONE: 2},
            bib_problems={"1 entry dropped unparsed by bibtexparser": 1},
            failures={"deterministic": 12, "transient": 1},
            backend_unavailable=1,
            stale_count=3,
        )
        text = sync.render_text(payload)
        assert "t9_2024, (+2 more)." in text
        assert "1 skipped (pdftotext unavailable)." in text
        assert "  no-PDF breakdown: 1 no file field in bib entry, 2 " in text
        assert "Review the 3 stale item(s) above" in text
        assert text.endswith(
            "Ledger:      /project/content/ledger.sqlite\nParsed text: /project/content/parsed/\n"
        )
        assert_renders_from_its_payload(sync.render_text, payload, tmp_path, monkeypatch)

    @pytest.mark.parametrize(
        "overrides", [{"remove_stale": True}, {"suspicious": True}, {"stale_count": 0}]
    )
    def test_the_stale_hint_is_left_out_when_it_does_not_apply(self, overrides):
        payload = sync_payload(**{"stale_count": 2, **overrides})
        assert "Review the" not in sync.render_text(payload)
