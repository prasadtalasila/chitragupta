"""`dossier list`, `export`, `backups`, `restore` and `rollback`'s text."""

from collections.abc import Iterator

from chitragupta.core.progname import prog_for
from chitragupta.cli.draft._dossier_lines import Line, out, stdout_of
from chitragupta.core.draft.dossier import DossierListPayload
from chitragupta.core.draft.dossier._archive import DossierExportPayload, DossierRestorePayload
from chitragupta.core.draft.dossier._backups import BackupEntry, DossierBackupsPayload
from chitragupta.core.draft.dossier._rollback import DossierRollbackPayload
from chitragupta.core.terminal_profile import quoted

_SHOWN = 10


def list_lines(payload: DossierListPayload) -> Iterator[Line]:
    if not payload["dossiers"]:
        yield out(f"No dossiers under {payload['dossiers_dir']}.\n")
        return
    for entry in payload["dossiers"]:
        marker = "   (draft missing)" if entry["draft_missing"] else ""
        yield out(f"  {entry['name']}{marker}\n")
    yield out(f"\n  {len(payload['dossiers'])} dossier(s) under {payload['relpath']}.\n")


def render_list(payload: DossierListPayload) -> str:
    return stdout_of(list_lines(payload))


def export_lines(payload: DossierExportPayload) -> Iterator[Line]:
    archive = payload["archive"]
    yield out(f"  {archive}  ({payload['count']} file(s), {payload['size'] / 1024:.1f} KiB)\n")
    if payload["tokens_lines"]:
        yield out(f"  tokens.jsonl: {payload['tokens_lines']} line(s) for these drafts\n")
    yield out("\n  Restore with:\n")
    yield out(f"    {prog_for('draft')} dossier restore {quoted(archive)} --force\n")


def render_export(payload: DossierExportPayload) -> str:
    return stdout_of(export_lines(payload))


# A member's name comes from whoever made the archive: raw, it could drive the terminal.
def _printable(text: str) -> str:
    return "".join(
        char if char.isprintable() else char.encode("unicode_escape").decode("ascii")
        for char in text
    )


def _backup_line(entry: BackupEntry) -> str:
    when = entry["made_at"][:16].replace("T", " ")
    says = entry["problem"] or entry["holds"]
    size = f"{entry['size'] / 1024:.1f} KiB"
    return f"  {_printable(entry['archive'])}  {when}  {size}  {_printable(says)}\n"


def backups_lines(payload: DossierBackupsPayload) -> Iterator[Line]:
    if not payload["backups"]:
        of = f" of {payload['name']}" if payload["name"] else ""
        yield out(f"No backup files{of} in the project folder yet; `dossier export` makes one.\n")
        return
    for entry in payload["backups"]:
        yield out(_backup_line(entry))
        if payload["name"] is None:
            yield from _listed([_printable(draft) for draft in entry["drafts"]])


def render_backups(payload: DossierBackupsPayload) -> str:
    return stdout_of(backups_lines(payload))


def restore_lines(payload: DossierRestorePayload) -> Iterator[Line]:
    performed, overwrite = payload["performed"], payload["overwrite"]
    yield out(f"{'Restored' if performed else 'Would restore'} into {payload['content_dir']}:\n")
    yield out(f"  {len(payload['new'])} new file(s)\n")
    yield out(
        f"  {len(overwrite)} existing file(s) "
        f"{'overwritten' if performed else 'would be OVERWRITTEN'}\n"
    )
    for path in overwrite[:_SHOWN]:
        yield out(f"    {path}\n")
    if len(overwrite) > _SHOWN:
        yield out(f"    ... and {len(overwrite) - _SHOWN} more\n")
    if payload["joined"]:
        yield out(
            f"  {len(payload['joined'])} authorship journal(s) "
            f"{'joined' if performed else 'would be joined'}, keeping every line here\n"
        )
    if payload["tokens_add"] or payload["tokens_present"]:
        added = "added" if performed else "to add"
        yield out(
            f"  tokens.jsonl: {payload['tokens_add']} lines {added}, "
            f"{payload['tokens_present']} already present\n"
        )
    if not performed:
        yield out("\n  Dry run. Re-run with --force to write:\n")
        archive = quoted(payload["archive"])
        yield out(f"    {prog_for('draft')} dossier restore {archive} --force\n")


def render_restore(payload: DossierRestorePayload) -> str:
    return stdout_of(restore_lines(payload))


def _listed(paths: list[str]) -> Iterator[Line]:
    for path in paths[:_SHOWN]:
        yield out(f"    {path}\n")
    if len(paths) > _SHOWN:
        yield out(f"    ... and {len(paths) - _SHOWN} more\n")


def rollback_lines(payload: DossierRollbackPayload) -> Iterator[Line]:
    performed = payload["performed"]
    yield out(f"{'Rolled back' if performed else 'Would roll back'} to {payload['snapshot']}:\n")
    yield out(
        f"  {len(payload['restore'])} file(s) {'written' if performed else 'would be WRITTEN'}\n"
    )
    yield from _listed(payload["restore"])
    if payload["left"]:
        yield out(f"  {len(payload['left'])} file(s) made since, left as they are\n")
        yield from _listed(payload["left"])
    if performed:
        yield out(f"\n  The state before it is kept as {payload['saved_as']}.\n")
    else:
        yield out("\n  Dry run. Re-run with --force to write:\n")
        yield out(
            f"    {prog_for('draft')} dossier rollback {quoted(payload['draft'])} "
            f"{payload['snapshot']} --force\n"
        )


def render_rollback(payload: DossierRollbackPayload) -> str:
    return stdout_of(rollback_lines(payload))
