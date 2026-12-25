"""Per-citekey style notes: what one example paper's prose does, in the drafting skill's own words,
beside a fingerprint of the paper's parsed text.

A note may never carry an 8-word run of the paper's text: `write` refuses one. Staleness is
re-derived on every read; an uncomputable fingerprint counts as stale.
"""

from pathlib import Path

from chitragupta.core import config, events, ledger_paths, overlap_index, results
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.citekey_safety import UnsafeCitekey, citekey_path
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import _moved
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.overlap_index_doc import words as fold_words
from chitragupta.core.refusals import Refusal

N = 8
HEADING = "# Style notes: "
FINGERPRINT = "- fingerprint: "


class StyleNotesError(Refusal):
    pass


def note_places(citekey: str) -> tuple[Path, Path]:
    """Where the note is written, and where an earlier release kept it."""
    try:
        new = citekey_path(config.STYLE_NOTES_DIR, citekey, ".md")
        return new, citekey_path(config.OLD_STYLE_NOTES_DIR, citekey, ".md")
    except UnsafeCitekey as exc:
        raise StyleNotesError(str(exc)) from exc


def note_path(citekey: str) -> Path:
    return note_places(citekey)[0]


def copied_runs(citekey: str, text: str, n: int = N) -> list[str]:
    """Each maximal run, as the lower-cased words."""
    item = overlap_index.ledger_item(citekey)
    if item is None:
        raise StyleNotesError(f"cannot compare against {citekey}: it has no parsed text.")
    pdf_hash, parsed_path = item
    grams = overlap_index.grams_for_citekey(citekey, pdf_hash, parsed_path, n)
    words = fold_words(text)
    runs: list[str] = []
    start = None
    last = None
    for index, gram in enumerate(overlap_index.gram_hashes(words, n)):
        if gram in grams:
            if start is None:
                start = index
            last = index
        elif start is not None:
            runs.append(" ".join(words[start : last + n]))
            start = None
    if start is not None:
        runs.append(" ".join(words[start : last + n]))
    return runs


def _fingerprint(con, citekey: str) -> str:
    return ledger_paths.parsed_fingerprint(
        con, citekey, StyleNotesError, keyed="A style note", then="write its note"
    )


def write(con, citekey: str, note: str) -> Path:
    note = note.strip()
    if not note:
        raise StyleNotesError("a style note cannot be empty")
    path, old = note_places(citekey)
    fingerprint = _fingerprint(con, citekey)
    runs = copied_runs(citekey, note)
    if runs:
        raise StyleNotesError(
            f"the note copies {len(runs)} run(s) of {citekey}'s own words, first: "
            f"{runs[0]!r}. Say it in your own words."
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomically(path, f"{HEADING}{citekey}\n\n{FINGERPRINT}{fingerprint}\n\n{note}\n")
    _moved.delete_old(path, old)
    return path


def _place(citekey: str) -> Path:
    """The notes name the folders, not each paper's file."""
    new, old = note_places(citekey)
    if not old.exists() or _moved.same(new, old):
        return new
    folder = f"{_moved.shown(config.OLD_STYLE_NOTES_DIR)}/"
    now = f"{_moved.shown(config.STYLE_NOTES_DIR)}/"
    if new.exists():
        found = new
        said = f"still holds a note that is not read: {now} has a newer one. Delete the old one."
    else:
        found, said = old, f"is read, but its place is now {now}. Move its files there."
    if results.once(("moved", old.parent, found == new)):
        events.note(f"[note] {folder} {said}")
    return found


def _text(citekey: str) -> str:
    try:
        return _place(citekey).read_text(encoding="utf-8")
    except FileNotFoundError:
        # A write made meanwhile moves the old note.
        return note_path(citekey).read_text(encoding="utf-8")


def _read_file(citekey: str) -> tuple[str, str] | None:
    try:
        text = _text(citekey)
    except (OSError, UnicodeDecodeError):
        return None
    _heading, _, rest = text.partition("\n\n")
    line, _, note = rest.partition("\n\n")
    note = note.strip()
    if not line.startswith(FINGERPRINT) or not note:
        return None
    return line.removeprefix(FINGERPRINT), note


def read(con, citekey: str) -> dict | None:
    stored = _read_file(citekey)
    if stored is None:
        return None
    fingerprint, note = stored
    try:
        current = _fingerprint(con, citekey)
    except StyleNotesError:
        current = None
    return {
        "citekey": citekey,
        "note": note,
        "fingerprint": fingerprint,
        "stale": current != fingerprint,
    }


class StyleNotesWritePayload(Envelope, results.Noted):
    path: str


class StyleNotesShowPayload(Envelope, results.Noted, total=False):
    citekey: str
    state: str
    note: str
    fingerprint: str


WRITE = Invocation("draft style-notes write", Positional("citekey"))


@results.command(WRITE)
def build_style_notes_write(citekey: str, note: str) -> StyleNotesWritePayload:
    with ledger.reading() as con:
        return StyleNotesWritePayload(path=str(write(con, citekey, note)))


SHOW = Invocation("draft style-notes show", Positional("citekey"))


@results.command(SHOW)
def build_style_notes_show(citekey: str) -> StyleNotesShowPayload:
    note_path(citekey)
    with ledger.reading() as con:
        found = read(con, citekey)
    if found is None:
        return StyleNotesShowPayload(citekey=citekey, state="missing")
    state = "stale" if found["stale"] else "fresh"
    return StyleNotesShowPayload(
        citekey=citekey, state=state, note=found["note"], fingerprint=found["fingerprint"]
    )
