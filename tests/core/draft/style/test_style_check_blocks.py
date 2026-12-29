from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.style import _rules, check_blocks as style_check_blocks

GLOSSARY = (
    "- **Digital twin** -- a model coupled to its physical twin both ways.\n"
    "- **Digital shadow (DS)** -- a model fed one way only.\n"
)
BLOCK = "::: {.check}\n**Check yourself.** Which?\n\n(a) A.\n(b) B.\n\n*Answer: (b).* Why.\n:::\n"


def make(isolated_config, body, genre="textbook-chapter", glossary=GLOSSARY, name="ch.md"):
    path = config.DRAFTS_DIR / "book" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    dossier.init(path, genre)
    scope = dossier.dossier_dir(path) / "scope.md"
    scope.write_text(scope.read_text(encoding="utf-8") + "\n" + glossary, encoding="utf-8")
    return path


def matches(draft):
    return [found["match"] for found in style_check_blocks.findings(draft)]


def test_a_section_introducing_a_term_without_a_block_is_reported(isolated_config):
    body = "# Twins\n\n## What a twin is\n\nTwo digital twins watch a pump.\n"
    (found,) = style_check_blocks.findings(make(isolated_config, body))
    assert found["rule"] == "chitragupta.SectionNoCheck"
    assert found["match"] == "What a twin is"
    assert found["line"] == 3
    assert found["repair"] == "review"
    assert "Digital twin" in found["message"]
    assert "references/check-yourself.md" in found["message"]


def test_a_section_closing_with_a_block_is_not_reported(isolated_config):
    body = "## What a twin is\n\nA digital twin.\n\n" + BLOCK
    assert matches(make(isolated_config, body)) == []


def test_the_bare_class_form_counts_as_a_block(isolated_config):
    body = "## What a twin is\n\nA digital twin.\n\n::: check\nQ?\n:::\n"
    assert matches(make(isolated_config, body)) == []


def test_a_term_introduced_earlier_is_not_reported_again(isolated_config):
    body = "## One\n\nA digital twin.\n\n" + BLOCK + "\n## Two\n\nThe digital twin again.\n"
    assert matches(make(isolated_config, body)) == []


def test_each_new_term_needs_its_own_section_block(isolated_config):
    body = "## One\n\nA digital twin.\n\n" + BLOCK + "\n## Two\n\nThe DS is one-way.\n"
    assert matches(make(isolated_config, body)) == ["Two"]


def test_the_name_of_an_acronym_term_counts(isolated_config):
    body = "## Shadows\n\nA digital shadow is one-way.\n"
    assert matches(make(isolated_config, body)) == ["Shadows"]


def test_apparatus_sections_neither_need_a_block_nor_introduce_terms(isolated_config):
    body = (
        "# Twins\n\n## Before You Start\n\nYou know a digital twin.\n\n"
        "## Learning Objectives\n\nDefine a digital twin.\n\n"
        "## 3.2 The test\n\nA digital twin closes both arrows.\n\n"
        "## Summary\n\nA digital shadow is one-way.\n\n"
        "## Exercises\n\nName a digital shadow.\n\n## References\n\nNone.\n"
    )
    assert matches(make(isolated_config, body)) == ["3.2 The test"]


def test_a_subsection_belongs_to_its_section(isolated_config):
    body = "## Twins\n\nIntro.\n\n### Detail\n\nA digital twin.\n\n" + BLOCK
    assert matches(make(isolated_config, body)) == []


def test_a_block_before_a_later_section_does_not_count_for_it(isolated_config):
    body = "## One\n\nIntro.\n\n" + BLOCK + "\n## Two\n\nA digital twin.\n"
    assert matches(make(isolated_config, body)) == ["Two"]


def test_a_block_inside_a_code_fence_does_not_count(isolated_config):
    body = "## Twins\n\nA digital twin.\n\n```markdown\n" + BLOCK + "```\n"
    assert matches(make(isolated_config, body)) == ["Twins"]


def test_a_term_inside_a_code_fence_does_not_introduce_it(isolated_config):
    body = "## Code\n\n```\ndigital twin\n```\n"
    assert matches(make(isolated_config, body)) == []


def test_a_term_inside_a_word_does_not_count(isolated_config):
    body = "## Shadows\n\nThe DSL is a language.\n"
    assert matches(make(isolated_config, body)) == []


def test_no_glossary_means_no_findings(isolated_config):
    body = "## Twins\n\nA digital twin.\n"
    assert matches(make(isolated_config, body, glossary="")) == []


def test_a_survey_is_not_checked(isolated_config):
    body = "## Twins\n\nA digital twin.\n"
    assert matches(make(isolated_config, body, genre="survey")) == []


def test_style_rules_runs_it():
    assert style_check_blocks.findings in _rules.PYTHON_CHECKS


def test_a_term_split_across_a_line_wrap_counts(isolated_config):
    body = (
        "## One\n\nThe digital\ntwin closes both arrows.\n\n"
        + BLOCK
        + "\n## Two\n\nA digital twin.\n"
    )
    assert matches(make(isolated_config, body)) == []


def test_a_y_to_ies_plural_counts(isolated_config):
    glossary = "- **Fidelity** -- how closely a model tracks its twin.\n"
    body = "## Levels\n\nTwo fidelities are compared.\n"
    assert matches(make(isolated_config, body, glossary=glossary)) == ["Levels"]


def test_a_parenthetical_qualifier_is_not_an_acronym(isolated_config):
    glossary = "- **Twin (physical)** -- the asset itself.\n"
    body = "## Assets\n\nA physical asset.\n\n## Twins\n\nThe twin is measured.\n"
    assert matches(make(isolated_config, body, glossary=glossary)) == ["Twins"]


def test_a_body_section_starting_with_summary_is_checked(isolated_config):
    body = "## Summary statistics of the pump\n\nA digital twin logs them.\n"
    assert matches(make(isolated_config, body)) == ["Summary statistics of the pump"]


def test_chapter_summary_and_further_reading_are_apparatus(isolated_config):
    body = (
        "## Chapter summary\n\nA digital twin.\n\n## Summary and where to go next\n\nA DS.\n\n"
        "## Further reading\n\nA digital shadow.\n\n## Exercises and solutions\n\nA DS.\n"
    )
    assert matches(make(isolated_config, body)) == []
