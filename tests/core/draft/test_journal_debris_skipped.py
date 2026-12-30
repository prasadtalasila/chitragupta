import tarfile

from chitragupta.core.draft import snapshots
from chitragupta.core import config
from chitragupta.core.journal import journal_debris, journal_dir
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import _rollback, _versions, dossier_dir
from chitragupta.core.draft.dossier import archive as _archive
from tests.kits.draft import versioned_draft as _draft

TXID = "20261216T101500-abcdef12"


def _crashed(draft):
    folder = dossier_dir(draft)
    temps = [
        draft.parent / f".{draft.name}.{TXID}.jtmp",
        folder / f".steering.md.{TXID}.jtmp",
    ]
    for temp in temps:
        temp.write_text("staged\n", encoding="utf-8")
    journal_dir().mkdir(parents=True, exist_ok=True)
    (journal_dir() / f"{TXID}.committed.json").write_text("{}\n", encoding="utf-8")
    return temps


def test_export_and_snapshots_skip_the_journal_folder_and_temps(isolated_config, tmp_path):
    draft = _draft()
    dossier.init(draft, "survey")
    _crashed(draft)
    out = tmp_path / "all.tar.gz"

    _archive.export([], out)
    snap = _versions.take(draft, trigger=snapshots.MANUAL, label="kept", with_dossier=True)

    with tarfile.open(out, "r:gz") as archive:
        names = archive.getnames()
    assert names
    assert not [name for name in names if name.endswith(".jtmp") or ".journal" in name]
    assert not list(snap.path.rglob("*.jtmp"))
    assert (snap.path / _versions.DOSSIER_COPY / "scope.md").is_file()


def test_a_temp_does_not_count_as_a_dossier_change(isolated_config):
    draft = _draft()
    dossier.init(draft, "survey")
    first = _versions.take(draft, trigger=snapshots.MARK_REVISION, with_dossier=True)
    _crashed(draft)

    again = _versions.take(draft, trigger=snapshots.MARK_REVISION, with_dossier=True)

    assert first is not None
    assert again is None


def test_rollback_neither_restores_nor_lists_a_temp(isolated_config):
    draft = _draft()
    dossier.init(draft, "survey")
    snap = _rollback.take_bind_snapshot(draft)
    held_temp = snap.path / _versions.DOSSIER_COPY / f".scope.md.{TXID}.jtmp"
    held_temp.write_text("old staged\n", encoding="utf-8")
    temps = _crashed(draft)

    plan = _rollback.plan_rollback(draft, snap.label)

    assert not [path for path in plan.held if path.name.endswith(".jtmp")]
    assert not [path for path in plan.left if path.name.endswith(".jtmp")]
    assert all(temp.read_text(encoding="utf-8") == "staged\n" for temp in temps)


def test_journal_debris_names_the_journal_folder_and_a_temp(isolated_config):
    assert journal_debris(journal_dir())
    assert journal_debris(journal_dir() / f"{TXID}.pending.json")
    assert journal_debris(config.DRAFTS_DIR / f".survey.md.{TXID}.jtmp")
    assert not journal_debris(config.DRAFTS_DIR / "survey.md")
    assert not journal_debris(config.DRAFTS_DIR / "notes.jtmp")
