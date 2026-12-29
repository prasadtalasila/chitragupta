"""`dossier list`, `export`, `backups`, `restore` and `rollback`'s text."""

from collections.abc import Iterator

from chitragupta.core.progname import prog_for
from chitragupta.cli.draft._dossier_command import BARE, Command, ERROR
from chitragupta.cli.draft._dossier_lines import Line, out
from chitragupta.core.draft.dossier import DossierError, DossierListPayload, build_dossier_list
from chitragupta.core.draft.dossier.archive import (
    DossierExportPayload,
    DossierRestorePayload,
    build_dossier_export,
    build_dossier_restore,
)
from chitragupta.core.draft.dossier.archive.backups import (
    BackupEntry,
    DossierBackupsPayload,
    build_dossier_backups,
)
from chitragupta.core.draft.dossier._rollback import DossierRollbackPayload, build_dossier_rollback
from chitragupta.core.printable import printable
from chitragupta.core.refusals import Conflict, NotFound, Refusal
from chitragupta.core.terminal_profile import quoted

_SHOWN = 10


def list_lines(payload: DossierListPayload) -> Iterator[Line]:
    if not payload["dossiers"]:
        yield out(f"No dossiers under {payload['dossiers_dir']}.\n")
        return
    for entry in payload["dossiers"]:
        marker = "   (draft missing)" if entry["draft_missing"] else ""
        yield out(f"  {printable(entry['name'])}{marker}\n")
    yield out(f"\n  {len(payload['dossiers'])} dossier(s) under {payload['relpath']}.\n")


def export_lines(payload: DossierExportPayload) -> Iterator[Line]:
    archive = payload["archive"]
    yield out(f"  {archive}  ({payload['count']} file(s), {payload['size'] / 1024:.1f} KiB)\n")
    if payload["tokens_lines"]:
        yield out(f"  tokens.jsonl: {payload['tokens_lines']} line(s) for these drafts\n")
    yield out("\n  Restore with:\n")
    yield out(f"    {prog_for('draft')} dossier restore {quoted(archive)} --force\n")


def _backup_line(entry: BackupEntry) -> str:
    when = entry["made_at"][:16].replace("T", " ")
    says = entry["problem"] or entry["holds"]
    size = f"{entry['size'] / 1024:.1f} KiB"
    return f"  {printable(entry['archive'])}  {when}  {size}  {printable(says)}\n"


def backups_lines(payload: DossierBackupsPayload) -> Iterator[Line]:
    if not payload["backups"]:
        of = f" of {payload['name']}" if payload["name"] else ""
        yield out(f"No backup files{of} in the project folder yet; `dossier export` makes one.\n")
        return
    for entry in payload["backups"]:
        yield out(_backup_line(entry))
        if payload["name"] is None:
            yield from _listed(entry["drafts"])


def restore_lines(payload: DossierRestorePayload) -> Iterator[Line]:
    performed, overwrite = payload["performed"], payload["overwrite"]
    yield out(f"{'Restored' if performed else 'Would restore'} into {payload['content_dir']}:\n")
    yield out(f"  {len(payload['new'])} new file(s)\n")
    yield out(
        f"  {len(overwrite)} existing file(s) "
        f"{'overwritten' if performed else 'would be OVERWRITTEN'}\n"
    )
    yield from _listed(overwrite)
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


def _listed(paths: list[str]) -> Iterator[Line]:
    for path in paths[:_SHOWN]:
        yield out(f"    {printable(path)}\n")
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


COMMANDS = {
    "list": Command(build_dossier_list, lambda _a: build_dossier_list(), list_lines, {}),
    "export": Command(
        build_dossier_export,
        lambda a: build_dossier_export(a.names, out=a.out, with_rendered=a.with_rendered, at=a.at),
        export_lines,
        {Refusal: ERROR},
    ),
    "backups": Command(
        build_dossier_backups,
        lambda a: build_dossier_backups(a.draft),
        backups_lines,
        {NotFound: ERROR, DossierError: ERROR},
    ),
    "restore": Command(
        build_dossier_restore,
        lambda a: build_dossier_restore(a.archive, force=a.force),
        restore_lines,
        {NotFound: BARE, DossierError: ERROR, Conflict: ERROR},
    ),
    "rollback": Command(
        build_dossier_rollback,
        lambda a: build_dossier_rollback(a.draft, a.version, force=a.force),
        rollback_lines,
        {Refusal: ERROR},
    ),
}
