import json

import pytest

from chitragupta.cli.draft import figures
from chitragupta.core import config

from tests.cli._refusal import refusal_in
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.core.draft.test_draft_figures import RECORDS, _write_index


class TestCli:
    def test_help_leaves_room_for_the_digest_exception(self, capsys):
        with pytest.raises(SystemExit):
            figures.main(["--help"])
        out = " ".join(capsys.readouterr().out.split())
        assert "never reproduce a source figure" not in out
        assert "verbatim digest" in out

    def test_it_prints_each_figure_with_its_citation(self, figured_paper, capsys):
        _write_index(RECORDS)
        assert figures.main(["a2024"]) == 0
        out = capsys.readouterr().out
        assert "Figure 3 of [@a2024], p.7" in out
        assert "picture_000002.png" in out

    def test_json_output_carries_the_records(self, figured_paper, capsys):
        _write_index(RECORDS)
        assert figures.main(["a2024", "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert [f["page"] for f in payload["figures"]] == [7, 9]
        assert payload["reason"] is None

    def test_the_text_is_rendered_from_the_printed_document(self, figured_paper, capsys):
        _write_index(RECORDS)
        document = assert_same_dict("draft figures", ["a2024"], capsys)
        assert [f["page"] for f in document["figures"]] == [7, 9]

    def test_an_unenriched_citekey_exits_zero(self, figured_paper, capsys):
        assert figures.main(["a2024"]) == 0
        assert "chitragupta.enrich" in capsys.readouterr().out

    def test_a_paper_with_no_figures_exits_zero_and_says_so(self, figured_paper, capsys):
        _write_index([])
        assert figures.main(["a2024"]) == 0
        assert "no figures" in capsys.readouterr().out

    def test_an_unknown_citekey_is_an_error_on_stderr(self, figured_paper, capsys):
        assert figures.main(["nosuchkey_2024"]) == 1
        assert "not in the ledger" in capsys.readouterr().err

    def test_a_refused_index_is_an_error_on_stderr_naming_the_value(self, figured_paper, capsys):
        _write_index([{**RECORDS[0], "image": "../../outside.png"}])
        assert figures.main(["a2024", "--json"]) == 1
        captured = capsys.readouterr()
        refusal_in(captured.out, "draft figures", "outside_project", 1)
        assert "[error]" in captured.err
        assert "../../outside.png" in captured.err

    def test_a_truncated_index_is_an_error_on_stderr_not_a_traceback(self, figured_paper, capsys):
        (config.DOCLING_DIR / "a2024.figures.json").write_text('[{"page": 7', encoding="utf-8")
        assert figures.main(["a2024"]) == 1
        err = capsys.readouterr().err
        assert "[error]" in err and "a2024.figures.json" in err
        assert "Traceback" not in err

    def test_json_reports_an_unenriched_citekey_too(self, figured_paper, capsys):
        assert figures.main(["a2024", "--json"]) == 0
        assert json.loads(capsys.readouterr().out)["reason"]


class TestLayerBoundary:
    def test_the_verb_is_registered(self):
        from chitragupta.cli.draft import VERBS

        assert VERBS["figures"][0] is figures


SHOWN = [
    {"citekey": "a2024", "figures": None, "reason": "no figure index for a2024"},
    {"citekey": "a2024", "figures": [], "reason": None},
    {
        "citekey": "a2024",
        "figures": [
            {**RECORDS[0], "image_path": "/p/content/docling/a.png"},
            {**RECORDS[1], "image_path": None},
        ],
        "reason": None,
    },
]


class TestRenderText:
    @pytest.mark.parametrize("payload", SHOWN)
    def test_renders_from_its_payload(self, payload, tmp_path, monkeypatch):
        assert_renders_from_its_payload(figures.render_text, payload, tmp_path, monkeypatch)

    def test_one_block_per_figure_the_citation_first(self):
        assert figures.render_text(SHOWN[2]) == (
            "a2024: 2 figure(s).\n"
            "\n  Figure 3 of [@a2024], p.7\n"
            "    caption: Figure 3. Sensor placement\n"
            "    image:   /p/content/docling/a.png\n"
            "\n  the figure on p.9 of [@a2024]\n"
        )

    @pytest.mark.parametrize("flags", [[], ["--json"]])
    def test_the_output_is_what_the_payload_renders(self, figured_paper, capsys, flags):
        _write_index(RECORDS)

        assert figures.main(["a2024", *flags]) == 0
        printed = capsys.readouterr().out

        payload = figures.build_figures("a2024")
        expected = json.dumps(payload, indent=2) + "\n" if flags else figures.render_text(payload)
        assert printed == expected

    def test_a_record_with_no_citation_leaves_the_lines_before_it(
        self, figured_paper, capsys, monkeypatch
    ):
        _write_index([RECORDS[0]])
        payload = figures.build_figures("a2024")
        payload["figures"].append({"page": 2})
        monkeypatch.setattr(figures, "build_figures", lambda *args, **kwargs: payload)

        with pytest.raises(KeyError, match="cite"):
            figures.main(["a2024"])

        assert capsys.readouterr().out == (
            "a2024: 2 figure(s).\n"
            "\n  Figure 3 of [@a2024], p.7\n"
            "    caption: Figure 3. Sensor placement\n"
            f"    image:   {payload['figures'][0]['image_path']}\n"
        )

    def test_a_record_with_no_citation_in_the_index_is_refused(self, figured_paper, capsys):
        _write_index([RECORDS[0], {"page": 2}])
        assert figures.main(["a2024"]) == 1
        assert "a2024.figures.json" in capsys.readouterr().err


from tests.core.draft.test_draft_figures import evidenced_draft  # noqa: E402,F401


class TestSectionMode:
    def test_it_prints_the_sections_figures(self, evidenced_draft, capsys):
        assert figures.main(["--draft", str(evidenced_draft), "--section", "2. Layers"]) == 0
        out = capsys.readouterr().out
        assert out.startswith("2. Layers: 1 figure(s) from kept evidence.\n")
        assert "Figure 3 of [@a2024], p.7" in out
        assert "picture_000002.png" in out
        assert "  unmatched: Figure 8 of [@a2024], p.9\n" in out

    def test_nothing_kept_says_so(self, evidenced_draft, capsys):
        assert figures.main(["--draft", str(evidenced_draft), "--section", "9. None"]) == 0
        assert capsys.readouterr().out == "9. None: no figure named in kept evidence.\n"

    def test_the_text_is_rendered_from_the_printed_document(self, evidenced_draft, capsys):
        document = assert_same_dict(
            "draft figures", ["--draft", str(evidenced_draft), "--section", "2. Layers"], capsys
        )
        assert document["section"] == "2. Layers"

    @pytest.mark.parametrize("argv", [[], ["a2024", "--draft", "x.md", "--section", "s"]])
    def test_a_mixed_or_missing_mode_exits_2(self, figured_paper, capsys, argv):
        assert figures.main(argv) == 2
        assert "give a citekey, or --draft and --section together" in capsys.readouterr().err

    def test_an_uncaptioned_record_prints_its_cite_alone(self, evidenced_draft, capsys):
        assert figures.main(["--draft", str(evidenced_draft), "--section", "3. Loop"]) == 0
        assert capsys.readouterr().out == (
            "3. Loop: 1 figure(s) from kept evidence.\n\n  the figure on p.9 of [@a2024]\n"
        )

    def test_a_draft_outside_the_drafts_tree_is_refused_not_a_traceback(
        self, figured_paper, capsys
    ):
        assert figures.main(["--draft", "/etc/passwd", "--section", "s", "--json"]) == 1
        captured = capsys.readouterr()
        assert "[error]" in captured.err
        refusal_in(captured.out, "draft figures", "refused", 1)
