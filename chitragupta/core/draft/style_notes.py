"""Per-citekey style notes (#1181): what one example paper's prose does,
written by the drafting skill in its own words and cached in
`content/style-notes/<citekey>.md` beside a fingerprint of the paper's
parsed text, as `tldr` caches a summary.

A note may never carry an 8-word run of the paper's text: `write` refuses
one, and `dossier style --check` looks for the same runs in `style.md`.
Staleness is re-derived on every read; an uncomputable fingerprint counts
as stale.

Usage:
    echo "<note>" | python -m chitragupta.draft style-notes write <citekey>
    python -m chitragupta.draft style-notes show <citekey> [--json]
"""

from pathlib import Path

from chitragupta.core import config, ledger_paths, overlap_index, results
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.citekey_safety import UnsafeCitekey, citekey_path
from chitragupta.core.corpus import ledger
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.overlap_index_doc import WORD
from chitragupta.core.refusals import Refusal

N = 8
HEADING = "# Style notes: "
FINGERPRINT = "- fingerprint: "


class StyleNotesError(Refusal):
    """A citekey the ledger doesn't hold, one with no parsed text yet, an
    empty note, or a note that copies the paper."""


def note_path(citekey: str) -> Path:
    try:
        return citekey_path(config.STYLE_NOTES_DIR, citekey, ".md")
    except UnsafeCitekey as exc:
        raise StyleNotesError(str(exc)) from exc


def copied_runs(citekey: str, text: str, n: int = N) -> list[str]:
    """Each maximal run of `n` or more words `text` shares with `citekey`'s
    parsed text, as the lower-cased words."""
    item = overlap_index.ledger_item(citekey)
    if item is None:
        raise StyleNotesError(f"cannot compare against {citekey}: it has no parsed text.")
    pdf_hash, parsed_path = item
    grams = overlap_index.grams_for_citekey(citekey, pdf_hash, parsed_path, n)
    words = WORD.findall(text.lower())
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
    path = note_path(citekey)
    fingerprint = _fingerprint(con, citekey)
    runs = copied_runs(citekey, note)
    if runs:
        raise StyleNotesError(
            f"the note copies {len(runs)} run(s) of {citekey}'s own words, first: "
            f"{runs[0]!r}. Say it in your own words."
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomically(path, f"{HEADING}{citekey}\n\n{FINGERPRINT}{fingerprint}\n\n{note}\n")
    return path


def _read_file(citekey: str) -> tuple[str, str] | None:
    """`(fingerprint, note)` as `write` stored them, or None."""
    try:
        text = note_path(citekey).read_text(encoding="utf-8")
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
