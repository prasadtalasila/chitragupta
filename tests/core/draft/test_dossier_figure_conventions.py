import pytest

from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import DossierError, _figure_conventions
from chitragupta.core.draft.dossier._init_style import build_dossier_init


def _scope(draft):
    return (dossier.dossier_dir(draft) / "scope.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("genre", ["survey", "thesis-chapter", "textbook-chapter"])
def test_init_with_the_flag_switches_it_on(drafts_survey, genre):
    payload = build_dossier_init(str(drafts_survey), genre, figure_conventions=True)
    target = dossier.dossier_dir(drafts_survey)
    assert "figure-conventions.md" in payload["created"]
    assert _figure_conventions.is_on(target)
    assert "references/conventions.md" in (target / "figure-conventions.md").read_text()
    assert _scope(drafts_survey).count("- figure-conventions: on\n") == 1


def test_an_existing_dossier_is_switched_on_without_losing_anything(drafts_survey):
    build_dossier_init(str(drafts_survey), "survey")
    target = dossier.dossier_dir(drafts_survey)
    (target / "evidence.md").write_text("# Kept evidence\n\n## a2024\n", encoding="utf-8")
    assert not _figure_conventions.is_on(target)
    payload = build_dossier_init(str(drafts_survey), "survey", figure_conventions=True)
    assert payload["created"] == ["figure-conventions.md"]
    assert (target / "evidence.md").read_text() == "# Kept evidence\n\n## a2024\n"
    assert _figure_conventions.is_on(target)


def test_a_second_switch_changes_nothing(drafts_survey):
    build_dossier_init(str(drafts_survey), "survey", figure_conventions=True)
    target = dossier.dossier_dir(drafts_survey)
    (target / "figure-conventions.md").write_text("# kept blocks\n", encoding="utf-8")
    scope = _scope(drafts_survey)
    payload = build_dossier_init(str(drafts_survey), "survey", figure_conventions=True)
    assert payload["created"] == []
    assert (target / "figure-conventions.md").read_text() == "# kept blocks\n"
    assert _scope(drafts_survey) == scope


@pytest.mark.parametrize("genre", ["tutorial", "deep-research", "digest"])
def test_other_genres_are_refused_before_anything_is_written(drafts_survey, genre):
    with pytest.raises(DossierError, match="survey, thesis-chapter and textbook-chapter"):
        build_dossier_init(str(drafts_survey), genre, figure_conventions=True)
    assert not dossier.dossier_dir(drafts_survey).exists()


def test_the_recorded_genre_wins_over_the_argument(drafts_survey):
    build_dossier_init(str(drafts_survey), "tutorial")
    with pytest.raises(DossierError):
        build_dossier_init(str(drafts_survey), "survey", figure_conventions=True)
    assert not _figure_conventions.is_on(dossier.dossier_dir(drafts_survey))


def test_a_scope_without_header_bullets_gets_the_line_appended(drafts_survey):
    build_dossier_init(str(drafts_survey), "survey")
    (dossier.dossier_dir(drafts_survey) / "scope.md").write_text("# Scope\n", encoding="utf-8")
    _figure_conventions.switch_on(drafts_survey, "survey")
    assert _scope(drafts_survey) == "# Scope\n- figure-conventions: on\n"
