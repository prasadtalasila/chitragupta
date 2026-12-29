from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import dossier_dir
from tests.webapp._papers import OVERVIEW, write
from tests.kits.draft import versioned_draft

DRAFT = "# Survey\n\n## Kept\n\ntext\n"
OUTLINE = (
    "# Survey\n\n## Kept\n\npicks:\n- `{key}`, p. 1: a\n\n"
    "## Gone\n\npicks:\n- `{key}`, p. ?: b\n- `sample_gone_2020`, p. 2: c\n"
)


def test_status_says_the_picks_the_lost_headings_and_the_keys_the_ledger_lost(
    isolated_config, capsys
):
    write((OVERVIEW,))
    draft = versioned_draft(text=DRAFT)
    dossier.init(draft, "survey")
    (dossier_dir(draft) / "outline.md").write_text(OUTLINE.format(key=OVERVIEW), encoding="utf-8")
    dossier_cli.main(["status", str(draft)])
    out = capsys.readouterr().out
    assert "\nPicks: 3 in 2 sections; 2 under a heading the draft no longer has\n" in out
    assert f"  no heading  Gone: {OVERVIEW}, p. ?\n" in out
    assert "  no heading  Gone: sample_gone_2020, p. 2\n" in out
    assert "  not in the ledger  sample_gone_2020\n" in out


def test_status_with_picks_all_in_place_says_only_the_count(isolated_config, capsys):
    write((OVERVIEW,))
    draft = versioned_draft(text=DRAFT)
    dossier.init(draft, "survey")
    (dossier_dir(draft) / "outline.md").write_text(
        f"## Kept\n\npicks:\n- `{OVERVIEW}`, p. 1: a\n", encoding="utf-8"
    )
    dossier_cli.main(["status", str(draft)])
    assert "\nPicks: 1 in 1 sections\n" in capsys.readouterr().out
