from chitragupta.cli.draft import retrieve
from chitragupta.core import config
from chitragupta.core.corpus import ledger

from tests.conftest import make_reference
from tests.core.corpus.test_retrieval_passages import FILLER, paragraph, seeded


class TestTheCli:
    def test_the_default_unit_is_the_document_and_is_unchanged(self, ledger_con, capsys):
        seeded(ledger_con, "a2024", [paragraph(f"greenhouse humidity {FILLER}")])
        (config.PARSED_DIR / "a2024.txt").write_text(
            f"greenhouse humidity {FILLER}\n", encoding="utf-8"
        )

        assert retrieve.main(["search", "greenhouse humidity"]) == 0
        assert "evidence --citekey" in capsys.readouterr().out

    def test_unit_passage_prints_the_paragraph_and_its_page(self, ledger_con, capsys):
        body = f"greenhouse humidity is regulated by the incubator {FILLER}"
        seeded(ledger_con, "a2024", [paragraph(body, page=7)])

        assert retrieve.main(["search", "greenhouse humidity", "--unit", "passage"]) == 0
        out = capsys.readouterr().out
        assert body in out
        assert "p.7" in out

    def test_a_passage_with_no_page_falls_back_to_its_reading_position(self, ledger_con, capsys):
        seeded(ledger_con, "a2024", [paragraph(f"greenhouse humidity {FILLER}", page=None)])

        retrieve.main(["search", "greenhouse humidity", "--unit", "passage"])

        assert "passage 0" in capsys.readouterr().out

    def test_an_empty_passage_ranking_says_so(self, ledger_con, capsys):
        seeded(ledger_con, "a2024", [paragraph(f"greenhouse humidity {FILLER}")])

        retrieve.main(["search", "blockchain consensus", "--unit", "passage"])

        assert "No results." in capsys.readouterr().out

    def test_sources_with_no_sidecar_are_named_rather_than_silently_absent(
        self, ledger_con, capsys
    ):
        seeded(ledger_con, "a2024", [paragraph(f"greenhouse humidity {FILLER}")])
        path = config.PARSED_DIR / "nosidecar2024.txt"
        path.write_text("greenhouse humidity\n", encoding="utf-8")
        ledger.upsert_reference(ledger_con, make_reference(citekey="nosidecar2024"))
        ledger.mark_parsed(ledger_con, "nosidecar2024", path)

        retrieve.main(["search", "greenhouse humidity", "--unit", "passage"])

        assert "1 parsed source(s) have no passage sidecar" in capsys.readouterr().out

    def test_no_such_note_when_every_source_has_one(self, ledger_con, capsys):
        seeded(ledger_con, "a2024", [paragraph(f"greenhouse humidity {FILLER}")])

        retrieve.main(["search", "greenhouse humidity", "--unit", "passage"])

        assert "no passage sidecar" not in capsys.readouterr().out

    def test_y_prev_with_the_passage_unit_is_refused_rather_than_ignored(self, ledger_con, capsys):
        seeded(ledger_con, "a2024", [paragraph(f"greenhouse humidity {FILLER}")])

        code = retrieve.main(
            ["search", "greenhouse", "--unit", "passage", "--y-prev", "some prose"]
        )

        assert code == 1
        assert "document-unit only" in capsys.readouterr().err
