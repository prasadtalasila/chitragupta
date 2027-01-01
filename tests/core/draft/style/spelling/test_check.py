import shutil
import subprocess

import pytest

from chitragupta.core import config, programs
from chitragupta.core.draft import dossier
from chitragupta.core.draft.style.spelling import check, words
from tests.conftest import content_draft

real_vale = pytest.mark.skipif(shutil.which("vale") is None, reason="vale is not installed")


@pytest.fixture
def draft(isolated_config):
    path = content_draft(isolated_config, "drafts/topic/survey.md")
    path.write_text("x\n", encoding="utf-8")
    return path


def matches(text, draft):
    return [finding["Match"] for finding in check.findings(text, draft)]


@real_vale
class TestFindings:
    def test_misspelt_words_are_found_where_they_are(self, draft):
        found = check.findings("We recieve teh data.", draft)
        assert found == [
            {
                "Check": "chitragupta.Spelling",
                "Match": match,
                "Line": 1,
                "Span": span,
                "Message": f"'{match}' may be misspelt.",
                "Severity": "warning",
            }
            for match, span in [("recieve", [4, 10]), ("teh", [12, 14])]
        ]

    @pytest.mark.parametrize(
        "text",
        [
            "`recieve`",
            "```\nrecieve\n```",
            "$recieve$",
            "$$\nrecieve\n$$",
            "<https://example.com/recieve>",
            "[@sample_recieve_2024]",
            "As @sample_recieve_2024 says.",
            'He said "recieve teh".',
            "> recieve teh",
            "## References\n\nrecieve teh\n",
            "## Further reading\n\nrecieve teh\n",
            "The colour and the color of a behaviour or behavior.",
            "Values are $5 and $10 here.",
        ],
    )
    def test_what_is_not_the_authors_prose_gives_nothing(self, draft, text):
        assert matches(text, draft) == []

    def test_a_copy_in_code_earlier_in_the_line_does_not_move_the_finding(self, draft):
        (found,) = check.findings("`abcq abcq` abcq here.", draft)
        assert found["Span"] == [13, 16]

    def test_a_listed_word_and_its_possessive_give_nothing(self, draft):
        words.add_word("Kritzinger")
        assert matches("Kritzinger’s work, and Kritzinger's too.", draft) == []

    def test_non_ascii_words_keep_their_columns(self, draft):
        text = "Gödel’s 𝔸 Kritzinger’s recieve."
        found = {f["Match"]: f["Span"] for f in check.findings(text, draft)}
        assert {match: text[a - 1 : b] for match, (a, b) in found.items()} == {
            match: match for match in found
        }
        assert "Kritzinger’s" in found and "recieve" in found

    def test_a_declared_style_exception_gives_nothing(self, draft):
        config.STYLE_DIR.mkdir(parents=True, exist_ok=True)
        (config.STYLE_DIR / "style_exceptions.toml").write_text(
            'terms = ["recieve"]\n', encoding="utf-8"
        )
        assert matches("We recieve.", draft) == []

    def test_a_latex_draft(self, isolated_config):
        draft = content_draft(isolated_config, "drafts/topic/main.tex")
        text = "\\section{Intro}\\label{sec:wrnog}\n    An indented recieve~\\ref{wrnog}.\n"
        (found,) = check.findings(text, draft)
        assert (found["Line"], found["Span"]) == (2, [17, 23])

    @pytest.mark.parametrize(
        "text", ["a~recieve~b", "word---recieve", "\\textbf{recieve} here", "\\emph{a recieve}"]
    )
    def test_latex_marks_do_not_hide_a_word(self, isolated_config, text):
        draft = content_draft(isolated_config, "drafts/topic/main.tex")
        assert matches(text, draft) == ["recieve"]

    def test_a_projects_own_vale_config_is_not_used(self, draft, monkeypatch, tmp_path):
        monkeypatch.setattr(config, "VALE_CONFIG_PATH", tmp_path / "absent.ini")
        assert matches("teh", draft) == ["teh"]

    def test_glossary_terms_are_accepted(self, draft):
        folder = dossier.dossier_dir(draft)
        folder.mkdir(parents=True)
        (folder / dossier.SCOPE_MD).write_text(
            "# Scope\n\n## Glossary\n\n- **Abcq** -- a term.\n", encoding="utf-8"
        )
        assert matches("The abcq.", draft) == []


def answering(monkeypatch, stdout, code=0):
    monkeypatch.setattr(programs, "resolve_program", lambda name: name)
    monkeypatch.setattr(
        check,
        "_run",
        lambda argv, **kwargs: subprocess.CompletedProcess(argv, code, stdout, "broken"),
    )


class TestUnavailable:
    def test_no_vale(self, draft, monkeypatch):
        monkeypatch.setattr(programs, "resolve_program", lambda name: None)
        with pytest.raises(check.SpellingUnavailable, match="not checked"):
            check.findings("teh", draft)

    @pytest.mark.parametrize(("stdout", "code"), [("", 2), ("not json", 0)])
    def test_a_run_that_fails(self, draft, monkeypatch, stdout, code):
        answering(monkeypatch, stdout, code)
        with pytest.raises(check.SpellingUnavailable, match="not checked"):
            check.findings("teh", draft)

    def test_a_span_that_does_not_read_its_match_is_dropped(self, draft, monkeypatch):
        row = '{"Check": "Vale.Spelling", "Match": "teh", "Line": %d, "Span": [%d, %d]}'
        answering(
            monkeypatch,
            '{"stdin.md": [' + ", ".join(row % at for at in [(1, 2, 4), (9, 1, 3)]) + "]}",
        )
        assert check.findings("teh teh", draft) == []

    def test_nothing_reported(self, draft, monkeypatch):
        answering(monkeypatch, "")
        assert check.findings("fine", draft) == []
