from chitragupta.core import config
from chitragupta.core.draft import dossier, style_key_terms, style_rules

BODY = (
    "# Title\n\n## Intro\n\nDrift matters here.\n\n## Method\n\nWe measure things.\n\n"
    "## References\n\nSomething.\n"
)


def make(isolated_config, body, terms):
    path = config.DRAFTS_DIR / "topic" / "d.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    dossier.init(path, "survey")
    if terms:
        scope = dossier.dossier_dir(path) / "scope.md"
        text = scope.read_text(encoding="utf-8").replace("- key_terms:", f"- key_terms: {terms}", 1)
        scope.write_text(text, encoding="utf-8")
    return path


def test_a_section_using_no_key_term_is_reported(isolated_config):
    draft = make(isolated_config, BODY, "drift, shadow")
    (found,) = style_key_terms.findings(draft)
    assert found["rule"] == "chitragupta.KeyTermsAbsent"
    assert found["line"] == 7
    assert found["match"] == "Method"
    assert found["repair"] == "review"
    assert "WRITING-STANDARDS.md" in found["message"]


def test_no_key_terms_means_no_findings(isolated_config):
    assert style_key_terms.findings(make(isolated_config, BODY, "")) == []


def test_references_section_is_not_reported(isolated_config):
    draft = make(isolated_config, "## Intro\n\nDrift.\n\n## References\n\nOther.\n", "drift")
    assert style_key_terms.findings(draft) == []


def test_a_final_glossary_is_not_reported(isolated_config):
    draft = make(isolated_config, "## Intro\n\nDrift.\n\n## Glossary\n\nOther.\n", "drift")
    assert style_key_terms.findings(draft) == []


def test_a_glossary_that_is_not_final_is_reported(isolated_config):
    draft = make(isolated_config, "## Glossary\n\nOther.\n\n## Intro\n\nDrift.\n", "drift")
    assert [f["match"] for f in style_key_terms.findings(draft)] == ["Glossary"]


def test_matching_is_whole_word_and_case_insensitive(isolated_config):
    body = "## A\n\nDRIFT here.\n\n## B\n\nDrifting here.\n"
    draft = make(isolated_config, body, "drift")
    assert [f["match"] for f in style_key_terms.findings(draft)] == ["B"]


def test_a_heading_with_no_body_is_not_reported(isolated_config):
    draft = make(isolated_config, "## Part\n\n### Sub\n\nDrift.\n", "drift")
    assert style_key_terms.findings(draft) == []


def test_a_draft_outside_content_has_no_findings(tmp_path):
    draft = tmp_path / "d.md"
    draft.write_text("## A\n\nText.\n", encoding="utf-8")
    assert style_key_terms.findings(draft) == []


def test_the_check_is_registered():
    assert style_key_terms.findings in style_rules.PYTHON_CHECKS
