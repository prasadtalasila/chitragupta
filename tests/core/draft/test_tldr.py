import json
import subprocess

import pytest

from chitragupta.core import config
from chitragupta.core.draft import tldr
from chitragupta.core.envelope import envelope
from tests.conftest import add_item
from tests.conftest import REPO_ROOT


class TestRoundTrip:
    def test_a_written_summary_reads_back_fresh(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        path = tldr.write(ledger_con, "smith2024", "A one-paragraph summary.")

        assert path == tldr.sidecar_path("smith2024")
        result = tldr.read(ledger_con, "smith2024")
        assert result["citekey"] == "smith2024"
        assert result["summary"] == "A one-paragraph summary."
        assert result["stale"] is False

    def test_the_summary_is_stripped(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        tldr.write(ledger_con, "smith2024", "  padded summary  \n")
        assert tldr.read(ledger_con, "smith2024")["summary"] == "padded summary"

    def test_writing_twice_overwrites(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        tldr.write(ledger_con, "smith2024", "first")
        tldr.write(ledger_con, "smith2024", "second")
        assert tldr.read(ledger_con, "smith2024")["summary"] == "second"


class TestStaleness:
    def test_a_reparse_marks_it_stale_rather_than_rewriting_it(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        tldr.write(ledger_con, "smith2024", "A summary.")
        before = tldr.sidecar_path("smith2024").read_bytes()

        config.PARSED_DIR.joinpath("smith2024.txt").write_text(
            "Completely different parsed text.", encoding="utf-8"
        )

        result = tldr.read(ledger_con, "smith2024")
        assert result["stale"] is True
        assert result["summary"] == "A summary."
        assert tldr.sidecar_path("smith2024").read_bytes() == before

    def test_a_reparse_producing_identical_text_stays_fresh(self, ledger_con):
        add_item("smith2024", "Unchanged text.")
        tldr.write(ledger_con, "smith2024", "A summary.")
        config.PARSED_DIR.joinpath("smith2024.txt").write_text("Unchanged text.", encoding="utf-8")
        assert tldr.read(ledger_con, "smith2024")["stale"] is False

    def test_reading_twice_does_not_write(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        tldr.write(ledger_con, "smith2024", "A summary.")
        before = tldr.sidecar_path("smith2024").read_bytes()
        tldr.read(ledger_con, "smith2024")
        tldr.read(ledger_con, "smith2024")
        assert tldr.sidecar_path("smith2024").read_bytes() == before

    def test_a_citekey_pruned_from_the_ledger_reads_as_stale(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        tldr.write(ledger_con, "smith2024", "A summary.")
        ledger_con.execute("DELETE FROM items WHERE citekey = ?", ("smith2024",))
        ledger_con.commit()
        assert tldr.read(ledger_con, "smith2024")["stale"] is True

    def test_a_sidecar_whose_fingerprint_is_null_also_reads_as_stale(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        tldr.write(ledger_con, "smith2024", "A summary.")
        path = tldr.sidecar_path("smith2024")
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["fingerprint"] = None
        path.write_text(json.dumps(payload), encoding="utf-8")
        ledger_con.execute("DELETE FROM items WHERE citekey = ?", ("smith2024",))
        ledger_con.commit()
        assert tldr.read(ledger_con, "smith2024")["stale"] is True


class TestMissingSummaryIsNotAnError:
    def test_no_sidecar_at_all(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        assert tldr.read(ledger_con, "smith2024") is None

    def test_a_corrupted_sidecar_reads_as_missing(self, ledger_con):
        config.TLDR_DIR.mkdir(parents=True, exist_ok=True)
        config.TLDR_DIR.joinpath("smith2024.json").write_text("not json", encoding="utf-8")
        assert tldr.read(ledger_con, "smith2024") is None

    def test_a_sidecar_with_no_summary_field_reads_as_missing(self, ledger_con):
        config.TLDR_DIR.mkdir(parents=True, exist_ok=True)
        config.TLDR_DIR.joinpath("smith2024.json").write_text(
            json.dumps({"citekey": "smith2024"}), encoding="utf-8"
        )
        assert tldr.read(ledger_con, "smith2024") is None


def _passage_sidecar(citekey, records):
    config.PARSED_DIR.mkdir(parents=True, exist_ok=True)
    config.PARSED_DIR.joinpath(f"{citekey}.passages.json").write_text(
        json.dumps([{"text": t, "label": lbl, "page": 1} for t, lbl in records]),
        encoding="utf-8",
    )


ABSTRACT_BODY = " ".join(f"word{i}" for i in range(60))


class TestResolveFallsBackToTheAuthorsAbstract:
    def test_a_hand_written_summary_wins_over_an_abstract(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        _passage_sidecar("smith2024", [("Abstract", "section_header"), (ABSTRACT_BODY, "text")])
        tldr.write(ledger_con, "smith2024", "A hand-written summary.")

        result = tldr.resolve(ledger_con, "smith2024")
        assert result["source"] == "human"
        assert result["summary"] == "A hand-written summary."

    def test_with_no_summary_the_abstract_stands_in(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        _passage_sidecar("smith2024", [("Abstract", "section_header"), (ABSTRACT_BODY, "text")])

        result = tldr.resolve(ledger_con, "smith2024")
        assert result["source"] == "abstract"
        assert result["summary"] == ABSTRACT_BODY

    def test_an_extracted_abstract_is_never_stale(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        _passage_sidecar("smith2024", [("Abstract", "section_header"), (ABSTRACT_BODY, "text")])
        config.PARSED_DIR.joinpath("smith2024.txt").write_text("Re-parsed.", encoding="utf-8")

        assert tldr.resolve(ledger_con, "smith2024")["stale"] is False

    def test_it_writes_no_sidecar(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        _passage_sidecar("smith2024", [("Abstract", "section_header"), (ABSTRACT_BODY, "text")])
        tldr.resolve(ledger_con, "smith2024")
        assert not tldr.sidecar_path("smith2024").exists()

    def test_a_paper_with_no_abstract_says_so(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        _passage_sidecar(
            "smith2024", [("1 Introduction", "section_header"), (ABSTRACT_BODY, "text")]
        )

        result = tldr.resolve(ledger_con, "smith2024")
        assert result["source"] == "none"
        assert result["summary"] is None

    def test_no_structural_sidecar_is_a_separate_answer(self, ledger_con):
        add_item("smith2024", "Original parsed text.")

        result = tldr.resolve(ledger_con, "smith2024")
        assert result["source"] == "unknown"
        assert result["summary"] is None

    def test_a_corrupted_tldr_sidecar_falls_through_to_the_abstract(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        _passage_sidecar("smith2024", [("Abstract", "section_header"), (ABSTRACT_BODY, "text")])
        config.TLDR_DIR.mkdir(parents=True, exist_ok=True)
        config.TLDR_DIR.joinpath("smith2024.json").write_text("not json", encoding="utf-8")

        assert tldr.resolve(ledger_con, "smith2024")["source"] == "abstract"


class TestRefusals:
    def test_an_unknown_citekey_is_refused(self, ledger_con):
        with pytest.raises(tldr.TldrError, match="not in the ledger"):
            tldr.write(ledger_con, "bogus2099", "A summary.")

    def test_a_citekey_with_no_parsed_text_is_refused(self, ledger_con):
        add_item("smith2024", parsed_text=None)
        with pytest.raises(tldr.TldrError, match="no parsed text yet"):
            tldr.write(ledger_con, "smith2024", "A summary.")

    def test_a_citekey_whose_parsed_file_is_gone_is_refused(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        config.PARSED_DIR.joinpath("smith2024.txt").unlink()
        with pytest.raises(tldr.TldrError, match="no parsed text yet"):
            tldr.write(ledger_con, "smith2024", "A summary.")

    def test_an_empty_summary_is_refused(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        with pytest.raises(tldr.TldrError, match="cannot be empty"):
            tldr.write(ledger_con, "smith2024", "   \n  ")

    def test_a_path_shaped_citekey_is_refused_before_it_becomes_a_path(self, ledger_con):
        with pytest.raises(tldr.TldrError, match="cannot name a file"):
            tldr.sidecar_path("../outside")

    def test_a_refusal_writes_no_sidecar(self, ledger_con):
        with pytest.raises(tldr.TldrError):
            tldr.write(ledger_con, "bogus2099", "A summary.")
        assert not tldr.sidecar_path("bogus2099").exists()


class TestNothingIsWrittenToTheLedger:
    def test_write_leaves_the_ledger_byte_identical(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        ledger_con.commit()
        before = config.LEDGER_PATH.read_bytes()

        tldr.write(ledger_con, "smith2024", "A summary.")

        assert config.LEDGER_PATH.read_bytes() == before

    def test_read_leaves_the_ledger_byte_identical(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        tldr.write(ledger_con, "smith2024", "A summary.")
        ledger_con.commit()
        before = config.LEDGER_PATH.read_bytes()

        tldr.read(ledger_con, "smith2024")

        assert config.LEDGER_PATH.read_bytes() == before


class TestTheSidecarIsGitignored:
    def test_git_ignores_the_path_the_module_actually_chooses(self):
        repo = REPO_ROOT
        candidate = tldr.sidecar_path("some-citekey-2024")

        result = subprocess.run(
            ["git", "check-ignore", "-q", str(candidate)],
            cwd=repo,
            capture_output=True,
            check=False,
        )
        assert result.returncode == 0, (
            f"{candidate} is NOT ignored by git -- content/tldr/ should be "
            "covered by .gitignore's blanket `content/*` rule."
        )


class TestBuilders:
    def test_write_returns_the_path_it_wrote(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        ledger_con.commit()

        payload = tldr.build_tldr_write("smith2024", "A summary.")

        assert payload == {
            **envelope(
                "draft tldr write", "python -m chitragupta.draft tldr write smith2024 --json"
            ),
            "path": str(tldr.sidecar_path("smith2024")),
            "notes": [],
        }
        assert tldr.read(ledger_con, "smith2024")["summary"] == "A summary."

    def test_show_is_resolve_plus_the_citekey_asked_for(self, ledger_con):
        add_item("smith2024", "Original parsed text.")
        ledger_con.commit()

        payload = tldr.build_tldr_show("smith2024")

        assert payload == {
            **envelope("draft tldr show", "python -m chitragupta.draft tldr show smith2024 --json"),
            **tldr.resolve(ledger_con, "smith2024"),
            "requested": "smith2024",
            "notes": [],
        }

    def test_an_unknown_citekey_is_refused(self, ledger_con):
        with pytest.raises(tldr.TldrError, match="not in the ledger"):
            tldr.build_tldr_write("bogus2099", "A summary.")
