"""The two ledger-vs-bib-file decisions a sync run makes before parsing: which references need work,
and which ledger rows the bib file no longer accounts for. Never calls back into `sync`.
"""

from chitragupta.core.corpus import bib_reader, ledger, sync_renames, sync_residue
from chitragupta.core import config, events
from chitragupta.core import ledger_tables


def _listed(kind: str, citekey: str, detail: str) -> None:
    events.emit({"kind": kind, "citekey": citekey, "detail": detail})


def _to_parse(con, references, reparse, parser_available, tally) -> list:
    """Every ledger call stays on the main thread (sqlite3 connections are not thread-safe, and
    sqlite has one writer); only the backend call is pooled.
    """
    to_parse = []
    try:
        for ref in references:
            # One transaction for the loop, not per reference (#511): each commit is a window for a
            # reader to see a half-written ledger. `vanished` catches a PDF gone since the bib read
            # (#556).
            vanished = []
            # With no parser a forced row would be demoted and its parsed text written off.
            needs_parse = ledger.upsert_reference(
                con,
                ref,
                force=reparse and parser_available,
                commit=False,
                on_missing_pdf=vanished.append,
            )
            resolution = _lost_pdf_reason(vanished[0]) if vanished else ref.pdf_resolution
            if vanished or not ref.pdf_path:
                tally.no_pdf += 1
                tally.no_pdf_reasons[resolution] += 1
                _listed("no_pdf", ref.citekey, bib_reader.PDF_RESOLUTION_LABELS[resolution])
                continue
            if not needs_parse and not reparse:
                tally.skipped += 1
                continue
            if not parser_available:
                tally.backend_unavailable += 1
                continue
            to_parse.append(ref)
    finally:
        # `finally` is what makes batching acceptable: docs/DESIGN.md rests on incremental commit
        # points surviving a crash or interrupt.
        con.commit()
    return to_parse


def _lost_pdf_reason(exc: OSError) -> str:
    """A gone file gets `bib_reader`'s own reason for that condition. Any other `OSError`
    (permissions, a failing disk) must not borrow it, as the documented remedy would be wrong
    (#556).
    """
    if isinstance(exc, (FileNotFoundError, NotADirectoryError)):
        return bib_reader.PDF_PATH_GONE
    return bib_reader.PDF_UNREADABLE


def _prune(con, seen_citekeys, notes=None) -> list[tuple[str, str | None]]:
    """The residue is reported before the deletion."""
    # Skipped when the bib yielded nothing: prune_missing is about to refuse, and a whole-ledger
    # residue report would bury that.
    if seen_citekeys:
        sync_residue.report([key for key, _path in ledger.find_stale(con, seen_citekeys)])
    pruned = ledger.prune_missing(con, seen_citekeys)
    for citekey, _parsed_path in pruned:
        _listed("pruned", citekey, _gone(notes, citekey))
    return pruned


# Reported, not raised as `ledger.PruneRefused`, which would end the run before its summary and
# with the wrong exit code (#841). Nothing is deleted until the read is whole.
def _refuse_prune(library, stale_count) -> None:
    events.report(
        f"  Refusing to prune: this read of {config.BIB_FILE_PATH.name} lost "
        f"{bib_reader.listed(library.unread)} (see the WARNING above), so a "
        "citekey missing from it may be "
        f"missing only from this read, not from your library. The {stale_count} "
        "stale item(s) below are reported, not deleted. Fix the bib file, "
        "re-export, and re-run with --remove-stale."
    )


def _plan(con, references, reparse, parser_available, tally) -> tuple[set[str], list]:
    """The citekey snapshot is taken before anything is written."""
    had = ledger.known_citekeys(con)
    return had, _to_parse(con, references, reparse, parser_available, tally)


def _record_and_report(
    con, library, remove_stale, had=frozenset()
) -> tuple[list[tuple[str, str | None]], list[tuple[str, str | None]], bool]:
    """Collection names are rewritten whole, so a rename keeps its slug. Renames are recorded before
    any prune, and not at all on a read that lost entries (#841). A read with no citekey at all
    records nothing: it would mark every cited key a defect.
    """
    seen = library.seen_citekeys
    notes = {}
    if seen:
        ledger_tables.replace_collection_names(con, library.tables.collection_names)
        con.commit()
    if seen and not library.unread:
        stale = [key for key, _path in ledger.find_stale(con, seen)]
        declared = library.tables.declared_renames
        renames, shared = sync_renames.detect(con, stale, seen, declared, seen - had)
        ledger_tables.replace_stale(con, set(stale))
        sync_renames.record(con, renames, seen)
        notes = sync_renames.suffixes(renames, shared)
    return _report_stale(con, library, remove_stale, notes)


def _gone(notes, citekey) -> str:
    return f"(no longer in {config.BIB_FILE_PATH.name}{(notes or {}).get(citekey, '')})"


def _report_stale(
    con, library, remove_stale, notes=None
) -> tuple[list[tuple[str, str | None]], list[tuple[str, str | None]], bool]:
    """Returns (pruned, stale, suspicious). Only the ledger row is removed, and only with
    --remove-stale: a short bib is more often a botched export than a removal. A read that lost
    entries (#841) is only reported. Stale is judged against `library.seen_citekeys`, not the
    references (#840).
    """
    seen_citekeys = library.seen_citekeys
    if remove_stale and not library.unread:
        return _prune(con, seen_citekeys, notes), [], False

    stale = ledger.find_stale(con, seen_citekeys)
    suspicious = not seen_citekeys and bool(stale)
    if suspicious:
        # An empty read against a full ledger is a botched export, so don't suggest --remove-stale.
        events.report(
            f"  SUSPICIOUS: the bib file yielded 0 references, so all "
            f"{len(stale)} ledger item(s) show as stale. This usually "
            f"means the bib file is empty, corrupted, or BIB_FILE is "
            f"misconfigured -- not that every citekey was actually "
            f"removed. Fix the export/path and re-run sync rather than "
            f"passing --remove-stale (which would refuse on this exact "
            f"shape)."
        )
    else:
        # The --remove-stale instruction is printed once, in the summary.
        if remove_stale and stale:
            _refuse_prune(library, len(stale))
        for citekey, _parsed_path in stale:
            _listed("stale", citekey, _gone(notes, citekey))
        # Between the names and the invitation to act: this default run is the moment the human
        # confirms.
        sync_residue.report([citekey for citekey, _parsed_path in stale])
    if stale:
        events.note(
            f"`chitragupta draft gate` fails a draft citing any of the {len(stale)} stale "
            "citekey(s) until the bib file holds it again."
        )
    return [], stale, suspicious
