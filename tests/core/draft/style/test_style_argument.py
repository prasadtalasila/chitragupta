import pytest

from chitragupta.core.draft import dossier
from chitragupta.core.draft.style import _argument
from tests.conftest import content_draft


def write(tmp_path, text, name="d.md"):
    draft = tmp_path / name
    draft.write_text(text, encoding="utf-8")
    return draft


def rules(draft):
    return [(f["rule"], f["line"]) for f in _argument.findings(draft)]


def with_genre(isolated_config, genre, text):
    draft = content_draft(isolated_config, "drafts/topic/lesson.md")
    draft.write_text(text, encoding="utf-8")
    scope = dossier.dossier_dir(draft)
    scope.mkdir(parents=True, exist_ok=True)
    (scope / dossier.SCOPE_MD).write_text(f"# Scope\n\n- genre: {genre}\n", encoding="utf-8")
    return draft


NARRATIVE = "# Method\n\nIntro.\n\nFirst, we searched the corpus. Then we read each paper.\n"


def test_research_narrative_reports(tmp_path):
    draft = write(tmp_path, NARRATIVE)
    assert rules(draft) == [("chitragupta.ResearchNarrative", 5)]


def test_research_narrative_needs_the_second_sentence(tmp_path):
    draft = write(tmp_path, "First, we searched the corpus. The corpus is small.\n")
    assert rules(draft) == []


def test_research_narrative_is_silent_in_a_tutorial(isolated_config):
    assert rules(with_genre(isolated_config, "tutorial", NARRATIVE)) == []


def test_research_narrative_reports_in_a_survey(isolated_config):
    draft = with_genre(isolated_config, "survey", NARRATIVE)
    assert rules(draft) == [("chitragupta.ResearchNarrative", 5)]


def test_research_narrative_in_code_is_left(tmp_path):
    draft = write(tmp_path, "```text\n" + NARRATIVE.split("\n\n")[2] + "```\n")
    assert rules(draft) == []


def test_citation_as_subject_reports_two_in_a_paragraph(tmp_path):
    draft = write(
        tmp_path,
        "Intro.\n\n\\citet{smith_simply_2020} found one bound. It is loose.\n"
        "\\citet{jones_novel_2021} found another.\n",
        "d.tex",
    )
    assert rules(draft) == [("chitragupta.CitationAsSubject", 3)]


def test_citation_as_subject_counts_name_et_al(tmp_path):
    draft = write(
        tmp_path,
        "Smith et al. (2020) found one bound. Jones et al. (2021) found another.\n",
    )
    assert rules(draft) == [("chitragupta.CitationAsSubject", 1)]


def test_citation_as_subject_leaves_one_per_paragraph(tmp_path):
    draft = write(
        tmp_path,
        "\\citet{smith_simply_2020} found one bound.\n\n\\citet{jones_novel_2021} found another.\n",
        "d.tex",
    )
    assert rules(draft) == []


def test_citation_as_subject_leaves_a_citation_mid_sentence(tmp_path):
    draft = write(
        tmp_path,
        "The bound holds, as \\citet{smith_simply_2020} found. "
        "It fails, as \\citet{jones_novel_2021} found.\n",
        "d.tex",
    )
    assert rules(draft) == []


def test_weak_ending_reports_in_the_last_section(tmp_path):
    draft = write(tmp_path, "## Method\n\nIt runs.\n\n## Outlook\n\nMore research is needed.\n")
    assert rules(draft) == [("chitragupta.WeakEnding", 7)]


def test_weak_ending_leaves_an_earlier_section(tmp_path):
    draft = write(tmp_path, "## Method\n\nMore research is needed.\n\n## Outlook\n\nIt runs.\n")
    assert rules(draft) == []


def test_weak_ending_skips_the_references(tmp_path):
    draft = write(
        tmp_path,
        "## Outlook\n\nIt may provide new insights.\n\n## References\n\n- A. Smith, 2020.\n",
    )
    assert rules(draft) == [("chitragupta.WeakEnding", 3)]


def test_weak_ending_reads_a_latex_section(tmp_path):
    draft = write(
        tmp_path,
        "\\section{Method}\nIt runs.\n\\section{Outlook}\nThis deserves further study.\n",
        "d.tex",
    )
    assert rules(draft) == [("chitragupta.WeakEnding", 4)]


def test_a_quoted_phrase_is_left(tmp_path):
    draft = write(
        tmp_path,
        '## Outlook\n\n> More research is needed.\n\nThey wrote "more research is needed".\n',
    )
    assert rules(draft) == []


def test_every_finding_is_for_a_person(tmp_path):
    draft = write(tmp_path, NARRATIVE + "\n## End\n\nMore research is needed.\n")
    found = _argument.findings(draft)
    assert len(found) == 2
    assert {f["repair"] for f in found} == {"review"}
    assert all("WRITING-STANDARDS.md §" in f["message"] for f in found)


@pytest.mark.parametrize(
    "quoted",
    [
        "The paper closes ``more research is needed''.",
        "\\begin{quote}\nMore research is needed.\n\\end{quote}",
    ],
)
def test_latex_quotations_are_exempt(tmp_path, quoted):
    draft = write(tmp_path, f"\\section{{End}}\n\n{quoted}\n", "d.tex")
    assert rules(draft) == []
