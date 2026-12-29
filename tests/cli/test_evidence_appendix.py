import json
import shlex
import subprocess

import pytest

from chitragupta.cli.draft import evidence
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import render

from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._refusal import refusal_in
from tests.cli._same_dict import assert_same_dict
from tests.conftest import content_draft, pandoc_available
from tests.core.draft.test_evidence_appendix import seed, write_dossier


class TestMain:
    def test_it_prints_the_written_path_and_returns_0(self, isolated_config, capsys):
        con = ledger.connect()
        seed(con, "doe_a_2024")
        con.close()
        draft = content_draft(isolated_config, "drafts/topic/survey.md")
        draft.write_text("Body [@doe_a_2024].\n", encoding="utf-8")
        write_dossier(draft, "## `doe_a_2024`\n\nquote: the span\n")

        assert evidence.main([str(draft)]) == 0
        assert "survey.evidence.md" in capsys.readouterr().out

    def test_nothing_to_show_says_so_and_still_returns_0(self, isolated_config, capsys):
        draft = content_draft(isolated_config, "drafts/topic/tutorial.md")
        draft.write_text("A lesson with no citations.\n", encoding="utf-8")

        assert evidence.main([str(draft)]) == 0
        assert "no quoted evidence recorded" in capsys.readouterr().out

    def test_a_citekey_missing_from_the_ledger_prints_an_error_and_returns_1(
        self, isolated_config, ledger_con, capsys
    ):
        draft = content_draft(isolated_config, "drafts/topic/survey.md")
        draft.write_text("Body [@ghost_x_2024].\n", encoding="utf-8")
        write_dossier(draft, "## `ghost_x_2024`\n\nquote: the span\n")

        assert evidence.main([str(draft)]) == 1
        assert "ghost_x_2024" in capsys.readouterr().err

    def test_a_draft_outside_the_content_directory_prints_an_error_and_returns_1(
        self, isolated_config, tmp_path, capsys
    ):
        outside = tmp_path / "elsewhere" / "survey.md"
        outside.parent.mkdir(parents=True)
        outside.write_text("Body [@doe_a_2024].\n", encoding="utf-8")

        assert evidence.main([str(outside)]) == 1
        assert "[error]" in capsys.readouterr().err

    def test_a_comma_list_format_is_a_usage_error(self, isolated_config, tmp_path, capsys):
        draft = tmp_path / "survey.md"
        draft.write_text("Body.\n", encoding="utf-8")

        with pytest.raises(SystemExit) as exc:
            evidence.main([str(draft), "--format", "md,tex,pdf"])
        assert exc.value.code == 2
        assert "md,tex,pdf" in capsys.readouterr().err


class TestRenderFailuresAreReportedNotRaised:
    def _quoted_draft(self, isolated_config):
        con = ledger.connect()
        seed(con, "doe_a_2024")
        con.close()
        draft = content_draft(isolated_config, "drafts/topic/survey.md")
        draft.write_text("Body [@doe_a_2024].\n", encoding="utf-8")
        write_dossier(draft, "## `doe_a_2024`\n\nquote: the span\n")
        return draft

    def test_a_missing_pandoc_is_reported_not_raised(self, isolated_config, monkeypatch, capsys):
        from chitragupta.core.draft.render_output._errors import MissingBinary

        draft = self._quoted_draft(isolated_config)
        monkeypatch.setattr(
            "chitragupta.core.draft.render_output.render",
            lambda *a, **k: (_ for _ in ()).throw(MissingBinary("pandoc not found")),
        )

        assert evidence.main([str(draft), "--format", "pdf"]) == 1
        assert "[missing-binary]" in capsys.readouterr().err

    def test_a_pandoc_failure_is_reported_not_raised(self, isolated_config, monkeypatch, capsys):
        draft = self._quoted_draft(isolated_config)

        def boom(*_args, **_kwargs):
            raise subprocess.CalledProcessError(1, ["pandoc"], stderr="pandoc said no")

        monkeypatch.setattr("chitragupta.core.draft.render_output.render", boom)

        assert evidence.main([str(draft), "--format", "pdf"]) == 1
        assert "pandoc said no" in capsys.readouterr().err

    @pytest.mark.parametrize("refused", render.REFUSED, ids=lambda kind: kind.__name__)
    def test_each_render_refusal_is_one_error_line(
        self, isolated_config, monkeypatch, capsys, refused
    ):
        draft = self._quoted_draft(isolated_config)

        def refuse(*_args, **_kwargs):
            raise refused("the render said no")

        monkeypatch.setattr("chitragupta.core.draft.render_output.render", refuse)

        assert evidence.main([str(draft), "--format", "bogus"]) == 1
        err = capsys.readouterr().err
        assert err.endswith("the render said no\n")
        assert err.startswith(("[error] ", "[missing-binary] "))
        assert "Traceback" not in err

    @pytest.mark.skipif(not pandoc_available, reason="pandoc not installed")
    def test_an_unknown_format_is_an_error_line_not_a_traceback(self, isolated_config, capsys):
        draft = self._quoted_draft(isolated_config)

        assert evidence.main([str(draft), "--format", "bogus"]) == 1
        err = capsys.readouterr().err
        assert err.startswith("[error] ")
        assert "Traceback" not in err

    def test_the_markdown_sidecar_survives_a_failed_pdf_render(
        self, isolated_config, monkeypatch, capsys
    ):
        draft = self._quoted_draft(isolated_config)

        def boom(*_args, **_kwargs):
            raise subprocess.CalledProcessError(1, ["pandoc"], stderr="pandoc said no")

        monkeypatch.setattr("chitragupta.core.draft.render_output.render", boom)
        evidence.main([str(draft), "--format", "pdf"])

        sidecar = isolated_config.RENDERED_DIR / "topic" / "survey.evidence.md"
        assert sidecar.is_file()
        assert '> "the span"' in sidecar.read_text(encoding="utf-8")


PAYLOADS = [
    {"input": "content/drafts/t.md", "path": None},
    {"input": "content/drafts/s.md", "path": "/p/content/rendered/s.evidence.md"},
]


class TestRenderText:
    @pytest.mark.parametrize("payload", PAYLOADS)
    def test_renders_from_its_payload(self, payload, tmp_path, monkeypatch):
        assert_renders_from_its_payload(evidence.render_text, payload, tmp_path, monkeypatch)

    def test_names_the_sidecar_or_says_there_is_none(self):
        nothing, written = (evidence.render_text(payload) for payload in PAYLOADS)
        assert nothing == (
            "content/drafts/t.md: no quoted evidence recorded -- no sidecar written\n"
        )
        assert written == "/p/content/rendered/s.evidence.md\n"

    def test_the_text_is_what_main_prints(self, isolated_config, capsys):
        con = ledger.connect()
        seed(con, "doe_a_2024")
        con.close()
        draft = content_draft(isolated_config, "drafts/topic/survey.md")
        draft.write_text("Body [@doe_a_2024].\n", encoding="utf-8")
        write_dossier(draft, "## `doe_a_2024`\n\nquote: the span\n")

        assert evidence.main([str(draft)]) == 0

        expected = evidence.render_text(evidence.build_evidence(str(draft)))
        assert capsys.readouterr().out == expected

    def test_a_private_use_note_goes_to_stderr(self, isolated_config, capsys):
        con = ledger.connect()
        seed(con, "doe_a_2024")
        con.close()
        draft = content_draft(isolated_config, "drafts/topic/survey.md")
        draft.write_text("Body [@doe_a_2024].\n", encoding="utf-8")
        write_dossier(draft, "## `doe_a_2024`\n\nquote: the  span\n")

        assert evidence.main([str(draft)]) == 0

        captured = capsys.readouterr()
        assert "shown as [U+F02D]" in captured.err
        assert captured.out.endswith("survey.evidence.md\n")


class TestRefusalStyles:
    def test_a_missing_key_prints_without_the_keyerrors_quotes(
        self, isolated_config, ledger_con, capsys
    ):
        draft = content_draft(isolated_config, "drafts/topic/survey.md")
        draft.write_text("Body [@ghost_x_2024].\n", encoding="utf-8")
        write_dossier(draft, "## `ghost_x_2024`\n\nquote: the span\n")

        assert evidence.main([str(draft)]) == 1

        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err.startswith("[error] citekey(s) cited")
        assert captured.err.endswith(": ghost_x_2024\n")


def _quoted(isolated_config, quote="the span"):
    con = ledger.connect()
    seed(con, "doe_a_2024")
    con.close()
    draft = content_draft(isolated_config, "drafts/topic/survey.md")
    draft.write_text("Body [@doe_a_2024].\n", encoding="utf-8")
    write_dossier(draft, f"## `doe_a_2024`\n\nquote: {quote}\n")
    return draft


class TestJson:
    def test_the_text_is_rendered_from_the_printed_document(self, isolated_config, capsys):
        draft = _quoted(isolated_config)
        lesson = content_draft(isolated_config, "drafts/topic/tutorial.md")
        lesson.write_text("A lesson with no citations.\n", encoding="utf-8")
        written = assert_same_dict("draft evidence", [str(draft)], capsys)
        nothing = assert_same_dict("draft evidence", [str(lesson), "--format", "pdf"], capsys)
        sidecar = isolated_config.RENDERED_DIR / "topic" / "survey.evidence.md"
        assert (written["path"], nothing["path"]) == (str(sidecar), None)
        assert written["command"] == shlex.join(
            ["python", "-m", "chitragupta.draft", "evidence", str(draft), "--json"]
        )
        assert nothing["command"].endswith(" --format pdf --json")

    def test_a_note_is_on_stderr_and_in_the_document(self, isolated_config, capsys):
        draft = _quoted(isolated_config, "the \uf02d span")
        assert evidence.main([str(draft)]) == 0
        text = capsys.readouterr()
        assert evidence.main([str(draft), "--json"]) == 0
        captured = capsys.readouterr()
        assert (
            captured.err
            == text.err
            == "".join(f"{note}\n" for note in json.loads(captured.out)["notes"])
        )
        assert "shown as [U+F02D]" in captured.err

    def test_a_refusal_is_one_document_and_its_line_on_stderr(
        self, isolated_config, ledger_con, capsys
    ):
        draft = content_draft(isolated_config, "drafts/topic/survey.md")
        draft.write_text("Body [@ghost_x_2024].\n", encoding="utf-8")
        write_dossier(draft, "## `ghost_x_2024`\n\nquote: the span\n")
        assert evidence.main([str(draft)]) == 1
        text = capsys.readouterr()
        assert evidence.main([str(draft), "--json"]) == 1
        captured = capsys.readouterr()
        refusal_in(captured.out, "draft evidence", "not_found", 1)
        assert captured.err == text.err

    def test_a_missing_pandoc_is_a_tool_missing_document(
        self, isolated_config, monkeypatch, capsys
    ):
        from chitragupta.core.draft.render_output._errors import MissingBinary

        draft = _quoted(isolated_config)

        def missing(*_args, **_kwargs):
            raise MissingBinary("pandoc not found")

        monkeypatch.setattr("chitragupta.core.draft.render_output.render", missing)
        assert evidence.main([str(draft), "--format", "pdf", "--json"]) == 1
        captured = capsys.readouterr()
        refusal_in(captured.out, "draft evidence", "tool_missing", 1)
        assert captured.err == "[missing-binary] pandoc not found\n"
