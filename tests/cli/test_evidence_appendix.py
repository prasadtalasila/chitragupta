import subprocess

import pytest

from chitragupta.cli.draft import evidence
from chitragupta.core.corpus import ledger

from tests.cli._purity import assert_renders_from_its_payload
from tests.conftest import content_draft
from tests.core.test_evidence_appendix import seed, write_dossier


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
