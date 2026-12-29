from chitragupta.cli.draft._dossier_run import RENDERS


def payload(**fields):
    base = {
        "dossier": "content/dossiers/x/survey",
        "created": [],
        "fingerprinted": True,
        "ledger": "l",
        "style": None,
        "language_set": None,
        "draft_created": None,
        "stage": None,
    }
    return {**base, **fields}


def test_a_fresh_style_prints_what_was_learnt_and_the_language_set():
    text = RENDERS["init"](
        payload(created=["scope.md", "style.md"], style="citekeys (5 papers)", language_set="en-GB")
    )
    assert "  created style.md\n" in text
    assert "  style learnt from citekeys (5 papers)\n" in text
    assert "  language set to en-GB\n" in text
    assert "already present" not in text


def test_an_existing_style_md_is_reported_as_kept():
    text = RENDERS["init"](payload(style="citekeys (5 papers)"))
    assert "  style.md already present, kept\n" in text
    assert "language set" not in text
    assert "already complete" not in text


def test_nothing_new_is_a_complete_dossier():
    assert RENDERS["init"](payload()).startswith("Dossier already complete")


def test_create_mode_says_what_it_created_first():
    text = RENDERS["init"](
        payload(created=["survey.md"], draft_created="content/drafts/x/survey.md")
    )
    assert text.startswith("Created content/drafts/x/survey.md.\nDossier: ")
