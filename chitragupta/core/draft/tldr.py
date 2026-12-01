"""Per-citekey TL;DR: a one-paragraph summary, so skimming a large corpus
does not mean opening every PDF. Written by a person, or -- for the
citekeys nobody has got to -- standing in as the authors' own abstract,
extracted verbatim.

Nothing here composes prose: `write` persists text someone else wrote,
and the fallback `_abstract.py` extracts the authors' words. Sending an
abstract-less paper's text to a model (#401) was declined. A written
summary may be LLM output, so it belongs to the drafting layer (SOUL.md),
in `content/tldr/`, per citekey rather than per draft.

For the written sidecar only: the fingerprint is a hash of the parsed
text, not a PDF stat, since a reparse can change the text without
touching the PDF. Staleness is re-derived on every read, never stored,
and an uncomputable fingerprint counts as stale. Extracted abstracts are
never stored (see `resolve`).

Usage:
    echo "<summary text>" | python -m chitragupta.draft tldr write <citekey>
    python -m chitragupta.draft tldr show <citekey> [--json]
"""

import hashlib
import json
from pathlib import Path

from chitragupta.core.draft import _abstract
from chitragupta.core import config, results
from chitragupta.core import ledger_paths
from chitragupta.core.corpus import ledger
from chitragupta.core.citekey_safety import UnsafeCitekey, citekey_path
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import Refusal


class TldrError(Refusal):
    """A citekey the ledger doesn't hold, one with no parsed text yet, or
    an empty summary."""


def sidecar_path(citekey: str) -> Path:
    """Where `citekey`'s TL;DR lives, one JSON file named as passages.py
    names its sidecar. Raises TldrError for a citekey that cannot name a
    file, as `show` reads this before any ledger lookup (#975).
    """
    try:
        return citekey_path(config.TLDR_DIR, citekey, ".json")
    except UnsafeCitekey as exc:
        raise TldrError(str(exc)) from exc


def _fingerprint(con, citekey: str) -> str:
    """sha256 hex of `citekey`'s current parsed text. Raises TldrError
    rather than returning None, since a fingerprint of nothing could never
    be told stale from fresh.
    """
    row = con.execute("SELECT parsed_path FROM items WHERE citekey = ?", (citekey,)).fetchone()
    if row is None:
        raise TldrError(
            f"{citekey} is not in the ledger -- run `python -m chitragupta.corpus sync`. "
            "A TL;DR is keyed to a citekey that already exists; it never mints one."
        )
    # A path outside `content/parsed/` counts as no parsed text (issue
    # 821), loudly; the value is relative to `config.PARSED_DIR` (#966).
    parsed = ledger_paths.parsed_file(row[0])
    if parsed is None or not parsed.is_file():
        raise TldrError(
            f"{citekey} has no parsed text yet -- run `python -m chitragupta.corpus "
            "sync` first, then summarise it."
        )
    text = parsed.read_text(encoding="utf-8", errors="replace")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def write(con, citekey: str, summary: str) -> Path:
    """Persist `summary` for `citekey`, keyed to its current parsed-text
    fingerprint. Overwrites whatever was recorded before."""
    summary = summary.strip()
    if not summary:
        raise TldrError("a TL;DR cannot be empty")
    fingerprint = _fingerprint(con, citekey)
    payload = {"citekey": citekey, "summary": summary, "fingerprint": fingerprint}
    path = sidecar_path(citekey)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def _read_sidecar(citekey: str) -> dict | None:
    """The raw payload `write` stored, or None for absent or unreadable:
    a missing summary is not an error."""
    try:
        payload = json.loads(sidecar_path(citekey).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return None
    if not isinstance(payload, dict) or not payload.get("summary"):
        return None
    return payload


def read(con, citekey: str) -> dict | None:
    """{"citekey", "summary", "fingerprint", "stale"} for `citekey`, or
    None if no summary has been written yet."""
    payload = _read_sidecar(citekey)
    if payload is None:
        return None
    try:
        current = _fingerprint(con, citekey)
    except TldrError:
        # Uncomputable is stale (#509/m-41): `None == None` once reported a
        # summary of an unseen parse as fresh.
        payload["stale"] = True
        return payload
    payload["stale"] = current != payload.get("fingerprint")
    return payload


def resolve(con, citekey: str) -> dict:
    """What `show` should report for `citekey`: one of four answers, in a
    dict that always carries `source`.

    | `source` | Meaning |
    | --- | --- |
    | `human` | Somebody wrote a TL;DR. `summary`, `fingerprint`, `stale` as `read` returns them |
    | `abstract` | Nobody did, so the authors' own abstract stands in |
    | `none` | Nobody did, and the paper has no abstract to fall back on |
    | `unknown` | Nobody did, and there is no structural sidecar, so nothing here can tell |

    A hand-written summary wins, and is the cheap path. `none` and
    `unknown` stay apart: one is about the paper, the other about how it
    was parsed (`_abstract.UNKNOWN`). An extracted abstract is never
    `stale`, being re-derived every call, which is why it is not stored.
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


# Kept off --json's stdout, which is the stored summary's record; the
# argument as typed is the text's (#1280's J left it out).
NOT_YET_PRINTED = ("requested",)


# The summary arrives on stdin and is no argument (#1275 C3).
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
