"""Per-citekey TL;DR, written by a person, or the authors' own abstract extracted verbatim.

Nothing here composes prose. The written sidecar's fingerprint is a hash of the parsed text, not a
PDF stat, since a reparse can change the text without touching the PDF. Staleness is re-derived on
every read, never stored.
"""

import json
from pathlib import Path

from chitragupta.core.corpus.passages import _abstract
from chitragupta.core import config, results
from chitragupta.core import ledger_paths
from chitragupta.core._atomic_write import write_authored
from chitragupta.core.corpus import ledger
from chitragupta.core.citekey_safety import UnsafeCitekey, citekey_path
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import Refusal


class TldrError(Refusal):
    pass


def sidecar_path(citekey: str) -> Path:
    """Raises TldrError for a citekey that cannot name a file, as `show` reads this before any
    ledger lookup.
    """
    try:
        return citekey_path(config.TLDR_DIR, citekey, ".json")
    except UnsafeCitekey as exc:
        raise TldrError(str(exc)) from exc


def _fingerprint(con, citekey: str) -> str:
    return ledger_paths.parsed_fingerprint(con, citekey, TldrError)


def write(con, citekey: str, summary: str) -> Path:
    """Overwrites whatever was recorded before."""
    summary = summary.strip()
    if not summary:
        raise TldrError("a TL;DR cannot be empty")
    fingerprint = _fingerprint(con, citekey)
    payload = {"citekey": citekey, "summary": summary, "fingerprint": fingerprint}
    path = sidecar_path(citekey)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_authored(path, json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return path


def _read_sidecar(citekey: str) -> dict | None:
    """None for absent or unreadable: a missing summary is not an error."""
    try:
        payload = json.loads(sidecar_path(citekey).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None
    if not isinstance(payload, dict) or not payload.get("summary"):
        return None
    return payload


def read(con, citekey: str) -> dict | None:
    """None if no summary has been written yet."""
    payload = _read_sidecar(citekey)
    if payload is None:
        return None
    try:
        current = _fingerprint(con, citekey)
    except TldrError:
        # Uncomputable is stale: `None == None` would report a summary of an unseen parse as fresh.
        payload["stale"] = True
        return payload
    payload["stale"] = current != payload.get("fingerprint")
    return payload


def resolve(con, citekey: str) -> dict:
    """`source` is `human`, `abstract`, `none` or `unknown`. A hand-written summary wins. `none`
    (the paper has no abstract) and `unknown` (no structural sidecar to look in) stay apart. An
    extracted abstract is never `stale`, being re-derived every call, and is never stored.
    """
    payload = read(con, citekey)
    if payload is not None:
        payload["source"] = "human"
        return payload
    found = _abstract.extract(citekey)
    if found is _abstract.UNKNOWN:
        return {"citekey": citekey, "summary": None, "source": "unknown"}
    if found is None:
        return {"citekey": citekey, "summary": None, "source": "none"}
    return {"citekey": citekey, "summary": found, "source": "abstract", "stale": False}


class TldrWritePayload(Envelope, results.Noted):
    path: str


class TldrShowPayload(Envelope, results.Noted, total=False):
    citekey: str
    summary: str | None
    source: str
    fingerprint: str
    stale: bool
    requested: str  # the citekey asked for, which the text names


# Kept off --json's stdout, which is the stored summary's record.
NOT_YET_PRINTED = ("requested",)


# The summary arrives on stdin and is no argument.
WRITE = Invocation("draft tldr write", Positional("citekey"))


@results.command(WRITE)
def build_tldr_write(citekey: str, summary: str) -> TldrWritePayload:
    """`summary` is read by the caller: a builder never reads stdin."""
    with ledger.reading() as con:
        return TldrWritePayload(path=str(write(con, citekey, summary)))


SHOW = Invocation("draft tldr show", Positional("citekey"))


@results.command(SHOW)
def build_tldr_show(citekey: str) -> TldrShowPayload:
    with ledger.reading() as con:
        result = resolve(con, citekey)
    return {**result, "requested": citekey}
