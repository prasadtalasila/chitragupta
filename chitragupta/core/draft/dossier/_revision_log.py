"""The `revisions.md` entry for rewrites a person accepted in the webapp. Not exported by the
package: `core.draft.authorship` imports it.
"""

from collections.abc import Iterator, Sequence
from datetime import date
from pathlib import Path

from chitragupta.core._journal_steps import write_unchanged
from chitragupta.core.draft import quotes
from chitragupta.core.draft.authorship._accepted import Accepted, replays
from chitragupta.core.draft.dossier_files import REVISIONS_MD, dossier_dir
from chitragupta.core.draft.draft_diff._sections import cuts
from chitragupta.core.failures import decoded
from chitragupta.core.refusals import Conflict

_WORDS = 8


def _plain(text: str) -> str:
    return " ".join(text.split()).replace("<!--", "<! --")


def _opening(words: str) -> str:
    held = words.split()
    return _plain(" ".join(held[:_WORDS]) + ("…" if len(held) > _WORDS else ""))


def _section(text: str, suffix: str, quote: str) -> tuple[int, str] | None:
    found = quotes.only(text, quote)
    line = text.count("\n", 0, found[0]) + 1 if found else 0
    held = [cut for cut in cuts(text, suffix) if cut.line <= line]
    return (held[-1].line, held[-1].title) if held else None


def _rewrites(
    draft: Path, before: str, after: str, accepted: Sequence[Accepted]
) -> Iterator[tuple[Accepted, tuple[int, str] | None]]:
    text = before
    for one, now in replays(before, after, accepted):
        if one.action:
            yield one, _section(text, draft.suffix, one.quote)
        text = now


def _entry(found: list[tuple[Accepted, tuple[int, str] | None]]) -> str:
    count = len(found)
    head = f"## {date.today().isoformat()} -- {count} rewrite{'s' * (count != 1)} accepted"
    lines = [f"{head} in the webapp", ""]
    titles = dict(sorted({where for _, where in found if where}))
    names = list(dict.fromkeys(filter(None, map(_plain, titles.values()))))
    if names:
        lines.append(f"Sections: {', '.join(names)}")
    lines += [f'- {_plain(one.label) or one.action}: "{_opening(one.quote)}"' for one, _ in found]
    return "\n".join(lines) + "\n"


def _append(path: Path, entry: str) -> None:
    kept = path.read_bytes()
    held = decoded(kept, path)
    eol = "\r\n" if "\r\n" in held else "\n"
    ended = held[len(held.rstrip("\r\n")) :].count("\n")
    gap = eol * max(0, 2 - ended) if held else ""
    text = held + gap + entry.replace("\n", eol)
    write_unchanged("The revision log", path, kept, text.encode("utf-8"))


def log_accepted(draft: Path, before: str, after: str, accepted: Sequence[Accepted]) -> None:
    """Writes nothing without a `revisions.md`. Raises `OSError` and `Refusal`."""
    path = dossier_dir(draft) / REVISIONS_MD
    found = list(_rewrites(draft, before, after, accepted))
    if not found or not path.is_file():
        return
    entry = _entry(found)
    try:
        _append(path, entry)
    except Conflict:
        # An agent wrote its own entry meanwhile: ours goes after it.
        _append(path, entry)
