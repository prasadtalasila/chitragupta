from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier._language import set_language
from chitragupta.core.draft.dossier._scope_fill import fill_scope
from chitragupta.core.draft.dossier._scope_read import filled_fields


def scope_of(draft):
    return (dossier.dossier_dir(draft) / "scope.md").read_text(encoding="utf-8")


def test_a_fresh_scope_has_no_filled_field(dossier_draft):
    dossier.init(dossier_draft, "survey")
    assert filled_fields(scope_of(dossier_draft), dossier_draft) == set()


def test_each_filled_field_is_named(dossier_draft):
    dossier.init(dossier_draft, "survey")
    fill_scope(
        dossier_draft,
        {
            "reader": "An engineer new to twins.",
            "covers": "Synchronisation.",
            "condition": "Twins drift.",
            "key_terms": ["twin"],
        },
    )
    set_language(dossier_draft, "en-GB")
    assert filled_fields(scope_of(dossier_draft), dossier_draft) == {
        "reader",
        "covers",
        "condition",
        "key_terms",
        "language",
    }


def test_every_other_field_is_named_too(dossier_draft):
    dossier.init(dossier_draft, "survey")
    fill_scope(
        dossier_draft,
        {
            "does_not_cover": "Vendors.",
            "consequence": "Bad calls.",
            "question": "How stale is too stale?",
            "objections": [("Twins are costly", "")],
        },
    )
    assert filled_fields(scope_of(dossier_draft), dossier_draft) == {
        "does_not_cover",
        "consequence",
        "question",
        "objections",
    }


def test_placeholder_comments_are_not_a_value(dossier_draft):
    dossier.init(dossier_draft, "survey")
    text = scope_of(dossier_draft)
    assert "## Reader\n\n<!--" in text
    assert "reader" not in filled_fields(text, dossier_draft)


def test_a_scope_with_no_such_section_or_field_names_nothing(dossier_draft):
    assert filled_fields("# Scope\n\n## Glossary\n", dossier_draft) == set()


def test_the_inline_comma_form_and_other_bullets_count_as_filled(dossier_draft):
    dossier.init(dossier_draft, "survey")
    scope = dossier.dossier_dir(dossier_draft) / "scope.md"
    text = scope_of(dossier_draft)
    text = text.replace("- key_terms:", "- key_terms: twin, sync", 1)
    text = text.replace("- objections:", "- objections:\n    * Twins are costly", 1)
    scope.write_text(text, encoding="utf-8")
    assert filled_fields(scope_of(dossier_draft), dossier_draft) == {"key_terms", "objections"}
