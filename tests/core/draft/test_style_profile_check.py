import pytest

from chitragupta.core.draft import style_profile, style_profile_check
from chitragupta.core.draft.dossier import STYLE_MD, dossier_dir
from chitragupta.core.draft.dossier._style_doc import Row, StyleDoc, render
from chitragupta.core.draft.style_profile import ProfileValeMissing

ROWS = {
    "avg-sentence-words": ("15.0", "22.0", "guidance"),
    "we-per-paragraph-max": ("0", "2", "review"),
    "heading-case": ("sentence", "sentence", "edit"),
}
DRAFT_TEXT = (
    "# Results Of The Study\n\nWe did it.\n\n# Plain heading\n\n"
    "We ran it. We saw it. We kept it. And we left.\n\n# Mixed\n"
)


def write_style(draft, overrides=None, conflicts=(), text=None):
    rows = {**ROWS, **(overrides or {})}
    doc = StyleDoc(
        "citekeys",
        ["sample_dt_overview_2024", "sample_dt_sync_2023", "sample_dt_factory_2022"],
        [Row(name, low, high, 3, "v", repair) for name, (low, high, repair) in rows.items()],
        "none",
        list(conflicts),
        "Vale 3.26.0",
    )
    target = dossier_dir(draft) / STYLE_MD
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text if text is not None else render(doc), encoding="utf-8")


def vale(monkeypatch, checks, calls=None):
    def run(blocks):
        if calls is not None:
            calls.append(blocks)
        return [{"Check": c, "block": i, "Line": 2 * i + 1} for c, i in checks]

    monkeypatch.setattr(style_profile, "run_profile_vale", run)


@pytest.fixture
def draft(survey_draft):
    survey_draft.write_text(DRAFT_TEXT, encoding="utf-8")
    return survey_draft


CHECKS = [
    ("profile.SentenceCase", 2),
    ("profile.We", 1),
    ("profile.We", 3),
    ("profile.We", 3),
    ("profile.We", 3),
    ("profile.We", 3),
    ("profile.SentenceCase", 0),
    ("profile.TitleCase", 0),
]


def test_no_style_md_means_no_findings_and_no_vale_run(draft, monkeypatch):
    calls = []
    vale(monkeypatch, [], calls)
    assert style_profile_check.profile_findings(draft) == ([], [])
    assert not calls


def test_a_draft_outside_the_drafts_tree_has_no_profile(tmp_path):
    loose = tmp_path / "loose.md"
    loose.write_text("Text.\n", encoding="utf-8")
    assert style_profile_check.profile_findings(loose) == ([], [])


def test_a_wrong_case_heading_and_a_wordy_paragraph_are_reported(draft, monkeypatch):
    write_style(draft)
    vale(monkeypatch, CHECKS)
    found, warnings = style_profile_check.profile_findings(draft)
    assert warnings == []
    by_rule = {f["rule"]: f for f in found}
    heading = by_rule["profile.HeadingCase"]
    assert heading["repair"] == "edit"
    assert heading["line"] == 5
    assert heading["match"] == "Plain heading"
    assert heading["source"] == "profile"
    assert "sentence" in heading["message"]
    assert "title" in heading["message"]
    paragraph = by_rule["profile.WePerParagraph"]
    assert paragraph["repair"] == "review"
    assert paragraph["line"] == 7
    assert paragraph["message"] == '"we" 4 times in one paragraph; the example papers\' most is 2'
    assert len(found) == 2


def test_a_both_heading_and_a_paragraph_at_the_maximum_never_fire(draft, monkeypatch):
    write_style(draft)
    vale(monkeypatch, [("profile.We", 1), ("profile.We", 1)])
    assert style_profile_check.profile_findings(draft) == ([], [])


def test_a_title_case_heading_is_reported_against_a_sentence_style(draft, monkeypatch):
    write_style(draft, {"heading-case": ("title", "title", "edit")})
    vale(monkeypatch, [("profile.TitleCase", 2)])
    found, _ = style_profile_check.profile_findings(draft)
    assert [f["match"] for f in found] == ["Plain heading"]


@pytest.mark.parametrize(
    "overrides",
    [
        {"heading-case": ("sentence", "sentence", "guidance")},
        {"heading-case": ("-", "-", "edit")},
    ],
)
def test_guidance_and_dash_features_produce_nothing(draft, monkeypatch, overrides):
    write_style(draft, {**overrides, "we-per-paragraph-max": ("-", "-", "review")})
    calls = []
    vale(monkeypatch, CHECKS, calls)
    assert style_profile_check.profile_findings(draft) == ([], [])
    assert not calls


def test_a_conflict_silences_its_feature_only(draft, monkeypatch):
    write_style(
        draft,
        conflicts=[
            {"feature": "heading-case", "standard": "s", "found-by": "table"},
            {"pattern": "p", "standard": "s", "found-by": "skill"},
        ],
    )
    vale(monkeypatch, CHECKS)
    found, warnings = style_profile_check.profile_findings(draft)
    assert [f["rule"] for f in found] == ["profile.WePerParagraph"]
    assert warnings == []


def test_an_unusable_bound_warns_naming_the_feature_and_the_other_still_runs(draft, monkeypatch):
    write_style(draft, {"we-per-paragraph-max": ("0", "abc", "review")})
    vale(monkeypatch, CHECKS)
    found, warnings = style_profile_check.profile_findings(draft)
    assert [f["rule"] for f in found] == ["profile.HeadingCase"]
    assert len(warnings) == 1
    assert "we-per-paragraph-max" in warnings[0]
    assert "abc" in warnings[0]


@pytest.mark.parametrize("high", ["nan", "inf"])
def test_a_non_finite_maximum_is_unusable(draft, monkeypatch, high):
    write_style(draft, {"we-per-paragraph-max": ("0", high, "review")})
    vale(monkeypatch, CHECKS)
    _, warnings = style_profile_check.profile_findings(draft)
    assert "we-per-paragraph-max" in warnings[0]


def test_an_unusable_heading_case_warns_and_the_other_still_runs(draft, monkeypatch):
    write_style(draft, {"heading-case": ("Title", "Title", "edit")})
    vale(monkeypatch, CHECKS)
    found, warnings = style_profile_check.profile_findings(draft)
    assert [f["rule"] for f in found] == ["profile.WePerParagraph"]
    assert "heading-case" in warnings[0]


def test_a_deleted_row_warns_naming_the_feature(draft, monkeypatch):
    write_style(draft)
    target = dossier_dir(draft) / STYLE_MD
    target.write_text(
        "".join(
            line
            for line in target.read_text(encoding="utf-8").splitlines(keepends=True)
            if not line.startswith("| we-per-paragraph-max")
        ),
        encoding="utf-8",
    )
    vale(monkeypatch, CHECKS)
    found, warnings = style_profile_check.profile_findings(draft)
    assert [f["rule"] for f in found] == ["profile.HeadingCase"]
    assert len(warnings) == 1
    assert "we-per-paragraph-max" in warnings[0]


def test_a_style_md_that_does_not_parse_gives_one_warning_and_no_findings(draft, monkeypatch):
    write_style(draft, text="# Style\n\nnot a style file\n")
    calls = []
    vale(monkeypatch, CHECKS, calls)
    found, warnings = style_profile_check.profile_findings(draft)
    assert found == []
    assert len(warnings) == 1
    assert "style.md" in warnings[0]
    assert not calls


def test_a_missing_vale_propagates_for_check_to_report(draft, monkeypatch):
    write_style(draft)

    def run(blocks):
        raise ProfileValeMissing("vale is not on PATH")

    monkeypatch.setattr(style_profile, "run_profile_vale", run)
    with pytest.raises(ProfileValeMissing):
        style_profile_check.profile_findings(draft)


def test_a_draft_with_no_paragraphs_has_no_findings(survey_draft, monkeypatch):
    survey_draft.write_text("# Only A Heading\n", encoding="utf-8")
    write_style(survey_draft)
    vale(monkeypatch, CHECKS)
    assert style_profile_check.profile_findings(survey_draft) == ([], [])
