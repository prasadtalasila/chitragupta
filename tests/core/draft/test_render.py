import shlex
import subprocess
from pathlib import Path

import pytest

from chitragupta.core.draft.render_output._request import RenderRequest
from chitragupta.core import envelope, page, reference_entries
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import render as core_render
from chitragupta.core.draft import render_output
from chitragupta.core.draft.render import RenderRefused, build_render
from chitragupta.core.draft.render_output._errors import MissingBinary
from chitragupta.core.draft.render_output._gate import UngatedDraft
from chitragupta.core.draft.render_output._math import MathMappingError
from chitragupta.core.figure import _look_draft
from chitragupta.core.refusals import NotFound
from tests.conftest import content_draft, reported
from tests.ledger_faults import damage_past_the_header
from tests.skeleton_kit import set_line, skeleton


def failing(exc):
    def fail(*_args, **_kwargs):
        raise exc

    return fail


class TestBuildRender:
    def test_a_markdown_render_returns_what_it_wrote(self, plain_draft, isolated_config):
        payload = build_render(str(plain_draft), "md")
        expected = isolated_config.RENDERED_DIR / "plain.md"
        assert payload == {
            "verb": "draft render",
            "command": shlex.join(["python", "-m", "chitragupta.draft", "render", str(plain_draft)])
            + " --format md --json",
            "version": envelope.version(),
            "output": str(expected),
            "format": "md",
            "looks": [],
            "notes": [],
        }
        assert expected.is_file()

    @pytest.mark.parametrize(
        "stage, marker, noted",
        [
            ("skeleton", "Your result", 1),
            ("expanding", "Point", 1),
            ("expanding", "Your result", 0),
            ("draft", "Point", 0),
        ],
    )
    def test_a_render_notes_a_draft_whose_prose_is_not_written(
        self, isolated_config, stage, marker, noted
    ):
        draft = skeleton(f"# T\n\n**{marker}:** r\n")
        set_line(draft, stage)
        notes = build_render(str(draft), "md")["notes"]
        assert len([note for note in notes if note.startswith("[skeleton] ")]) == noted

    def test_a_drafts_problems_leave_as_notes(self, isolated_config, emitted):
        draft = content_draft(isolated_config, "drafts/t.md")
        draft.write_text("<!-- table: bare -->\n\n| a |\n|---|\n| 1 |\n", encoding="utf-8")
        build_render(str(draft), "md")
        assert "[table] `bare` has no caption line" in reported(emitted, "note")
        assert reported(emitted) == ""

    def test_a_pdf_records_and_notes_its_figures_looks(self, plain_draft, monkeypatch, emitted):
        pdf = plain_draft.with_suffix(".pdf")
        monkeypatch.setattr(render_output, "render", lambda *a, **k: pdf)
        refreshed = []
        monkeypatch.setattr(
            _look_draft, "refresh", lambda d, p, o: refreshed.append((d, p, o)) or "done"
        )
        monkeypatch.setattr(_look_draft, "notes", lambda r: [f"[figure-look] {r}"])
        payload = build_render(str(plain_draft), output_dir=str(plain_draft.parent))
        assert refreshed == [(plain_draft, pdf, plain_draft.parent)]
        assert payload["looks"] == ["[figure-look] done"]
        assert reported(emitted, "note") == "[figure-look] done\n"

    def test_another_format_refreshes_no_looks(self, plain_draft, monkeypatch):
        monkeypatch.setattr(render_output, "render", lambda *a, **k: Path("out.tex"))
        monkeypatch.setattr(_look_draft, "refresh", failing(AssertionError("refreshed")))
        assert build_render(str(plain_draft), "tex")["looks"] == []

    def test_its_options_reach_render(self, plain_draft, monkeypatch):
        seen = []
        monkeypatch.setattr(
            render_output, "render", lambda request: seen.append(request) or Path("o.tex")
        )
        build_render(
            str(plain_draft),
            "tex",
            margin="2cm",
            fragment=True,
            index_terms="t.json",
            omit_solutions=True,
        )
        assert seen == [
            RenderRequest(
                str(plain_draft),
                "tex",
                margin="2cm",
                fragment=True,
                index_terms="t.json",
                omit_solutions=True,
            )
        ]

    def test_its_defaults_are_the_article_page(self):
        request = RenderRequest("d.md")
        for field in ("documentclass", "fontsize", "papersize", "margin"):
            assert getattr(request, field) == getattr(page.ARTICLE, field)


class TestAPathNamingNoFile:
    @pytest.mark.parametrize(
        "options", [{}, {"fragment": True}, {"fragment": True, "index_terms": "t.json"}]
    )
    def test_a_missing_draft_is_not_found_exit_2_before_any_render(
        self, isolated_config, monkeypatch, options
    ):
        monkeypatch.setattr(render_output, "render", failing(AssertionError("rendered")))
        missing = isolated_config.CONTENT_DIR / "drafts" / "missing.md"

        with pytest.raises(NotFound) as raised:
            build_render(str(missing), "tex", **options)

        assert str(raised.value) == f"render: no such file: {missing}"
        assert raised.value.exit_code == 2
        assert raised.value.envelope["verb"] == "draft render"
        assert not isolated_config.RENDERED_DIR.exists()

    def test_a_directory_is_refused_as_one(self, isolated_config, monkeypatch):
        monkeypatch.setattr(render_output, "render", failing(AssertionError("rendered")))
        folder = isolated_config.CONTENT_DIR / "drafts"
        folder.mkdir(parents=True)

        with pytest.raises(NotFound) as raised:
            build_render(str(folder), "pdf")

        assert str(raised.value) == f"render: is a directory: {folder}"
        assert raised.value.exit_code == 2

    def test_a_missing_draft_wins_over_an_unreadable_ledger(self, isolated_config):
        ledger.connect().close()
        damage_past_the_header(isolated_config.LEDGER_PATH)
        missing = isolated_config.CONTENT_DIR / "missing.md"

        with pytest.raises(NotFound) as raised:
            build_render(str(missing), "md")

        assert raised.value.exit_code == 2


class TestRefusals:
    @pytest.mark.parametrize(
        "failure",
        [MathMappingError("renamed or moved"), UngatedDraft("the citation gate refuses")],
        ids=["math", "gate"],
    )
    def test_a_failure_that_is_no_refusal_keeps_its_text(self, plain_draft, monkeypatch, failure):
        monkeypatch.setattr(render_output, "render", failing(failure))
        with pytest.raises(RenderRefused) as caught:
            build_render(str(plain_draft), "tex")
        assert str(caught.value) == str(failure)
        assert caught.value.exit_code == 1
        assert caught.value.__cause__ is failure

    def test_pandoc_failing_carries_its_stderr(self, plain_draft, monkeypatch):
        failure = subprocess.CalledProcessError(43, ["pandoc"], stderr="! LaTeX Error")
        monkeypatch.setattr(render_output, "render", failing(failure))
        with pytest.raises(RenderRefused, match="^pandoc failed: ! LaTeX Error$"):
            build_render(str(plain_draft), "pdf")

    def test_pandoc_with_no_stderr_names_the_process(self, plain_draft, monkeypatch):
        failure = subprocess.CalledProcessError(43, ["pandoc"])
        monkeypatch.setattr(render_output, "render", failing(failure))
        with pytest.raises(RenderRefused) as caught:
            build_render(str(plain_draft), "pdf")
        assert str(caught.value) == f"pandoc failed: {failure}"

    def test_a_key_gone_mid_render_is_its_message_without_quotes(self, plain_draft, monkeypatch):
        gone = reference_entries.MissingCitekey("missing: smith2024")
        monkeypatch.setattr(render_output, "render", failing(gone))
        with pytest.raises(RenderRefused, match="^missing: smith2024$"):
            build_render(str(plain_draft), "md")

    def test_a_key_gone_with_no_message_is_empty(self, plain_draft, monkeypatch):
        monkeypatch.setattr(render_output, "render", failing(reference_entries.MissingCitekey()))
        with pytest.raises(RenderRefused) as caught:
            build_render(str(plain_draft), "md")
        assert str(caught.value) == ""

    def test_a_refusal_of_its_own_passes_through(self, plain_draft, monkeypatch):
        missing = MissingBinary("pandoc not found.")
        monkeypatch.setattr(render_output, "render", failing(missing))
        with pytest.raises(MissingBinary) as caught:
            build_render(str(plain_draft), "pdf")
        assert caught.value is missing

    def test_an_unrelated_keyerror_is_not_converted(self, plain_draft, monkeypatch):
        monkeypatch.setattr(render_output, "render", failing(KeyError("not a citekey problem")))
        with pytest.raises(KeyError):
            build_render(str(plain_draft), "md")

    def test_the_hints_follow_pandocs_stderr(self, plain_draft, monkeypatch):
        failure = subprocess.CalledProcessError(43, ["pandoc"], stderr="err")
        monkeypatch.setattr(render_output, "render", failing(failure))
        monkeypatch.setattr(core_render, "_figure_repair_hint", lambda arg: f"\n[figure] {arg}")
        monkeypatch.setattr(core_render, "_unicode_repair_hint", lambda err: "\n[unicode] u")
        monkeypatch.setattr(core_render, "undefined_command_hint", lambda e, a: "\n[preamble] p")
        with pytest.raises(RenderRefused) as caught:
            build_render(str(plain_draft), "pdf")
        assert str(caught.value) == (
            f"pandoc failed: err\n[figure] {plain_draft}\n[unicode] u\n[preamble] p"
        )
