"""Checks that a bib file is what it looks like, before `bib_reader` turns its entries into
references. Stdlib only.
"""

import re
from collections import Counter
from collections.abc import Collection

from chitragupta.core import events
from chitragupta.core.citekey_safety import citekey_problem

_NON_ENTRY_TYPES = {"comment", "string", "preamble"}
# Both `@type{` and `@type(`, or a paren-form file is under-counted and a genuine drop hidden.
# `bib_parse` splits on this same pattern: an entry start one of them misses is a drop the other
# cannot see.
ENTRY_START_RE = re.compile(r"^[ \t]*@(\w+)\s*[{(]", re.MULTILINE)
BLOCK_TOKEN_RE = re.compile(r'[{}")@]')


def block_has_fields(body: str) -> bool:
    """Whether an `@`-block's body carries anything past its citekey: bibtexparser rightly drops a
    Zotero stub that holds only a key. `body` runs to the next `@`-block, not a matched close brace:
    a brace-matcher would swallow the rest of the file on the unbalanced entry this warning exists
    to catch.
    """
    body = body.rstrip()
    if body.endswith(("}", ")")):
        body = body[:-1].rstrip()
    _, comma, fields = body.partition(",")
    return bool(comma and fields.strip())


def count_raw_entries(text: str, kept_types: Collection[str] | None = None) -> int:
    """Entry blocks in the raw text, parsed or not. bibtexparser silently skips an entry it cannot
    parse, so this count is the only way to see a drop. `kept_types` excludes types the parser
    ignores by design (#888).
    """
    starts = _entry_starts(text)
    ends = [m.start() for m in starts[1:]] + [len(text)]
    return sum(
        1
        for m, end in zip(starts, ends)
        if _counted_type(m.group(1).lower(), kept_types) and block_has_fields(text[m.end() : end])
    )


def _entry_starts(text: str) -> list:
    """The `@type{` lines that open an entry, skipping those inside a field value (#965). Either
    sign suffices, brace depth <= 1 or a blank line before it: depth alone stops counting after an
    unbalanced entry, and the blank line alone misses a file without separators.
    """
    matches = list(ENTRY_START_RE.finditer(text))
    ats = {match.start(1) - 1 for match in matches}
    starts, depth, scanned, quoted = [], 0, 0, set()
    for match in matches:
        start = match.start()
        if match.start(1) - 1 in quoted:
            continue
        depth += text.count("{", scanned, start) - text.count("}", scanned, start)
        scanned = start
        previous_line = text[text.rfind("\n", 0, max(start - 1, 0)) + 1 : max(start - 1, 0)]
        if depth <= 1 or not previous_line.strip():
            starts.append(match)
        quoted |= _quoted_ats(text, match.end() - 1, ats)
    return starts


def _quoted_ats(text: str, opener: int, ats: set[int]) -> set[int]:
    """Which of `ats` sit inside a field value of the block opened at `opener`: `bib_parse` hides
    those from the parser, so they are no entries. Empty when the block never closes. An `@`
    between two fields is not one of them: an unbalanced entry can run on over real ones. The scan
    stops there, or a file of unclosed entries costs quadratic time.
    """
    found, depth, in_quotes = set(), 0, False
    for token in BLOCK_TOKEN_RE.finditer(text, opener + 1):
        char = token.group()
        if char == "{":
            depth += 1
        elif char == "}" and depth == 0:
            return found if text[opener] == "{" else set()
        elif char == "}":
            depth -= 1
        elif char == ")" and depth == 0 and text[opener] == "(":
            return found
        elif char == '"' and depth == 0:
            in_quotes = not in_quotes
        elif char == "@" and token.start() in ats:
            if not (depth or in_quotes):
                return set()
            found.add(token.start())
    return set()


def _counted_type(entry_type: str, kept_types: Collection[str] | None) -> bool:
    if entry_type in _NON_ENTRY_TYPES:
        return False
    return kept_types is None or entry_type in kept_types


def dropped_entries(
    raw_text: str, parsed_count: int, bib_name: str, kept_types: Collection[str] | None = None
) -> int:
    """Carried on `bib_reader.Library`, so a lossy read cannot drive `--remove-stale`."""
    raw_count = count_raw_entries(raw_text, kept_types)
    if parsed_count >= raw_count:
        return 0
    events.report(
        f"  WARNING: bibtexparser parsed {parsed_count} entries but "
        f"{bib_name} has {raw_count} @entry block(s) -- "
        f"{raw_count - parsed_count} may have been silently dropped "
        "(bibtexparser skips an entry it can't parse -- e.g. unbalanced "
        "braces/quotes -- without raising). Check the file by hand for "
        "an entry whose citekey doesn't show up in this run's output."
    )
    return raw_count - parsed_count


# Every entry sharing a key is skipped, never one picked: that is guessing which paper a key means
# (#840). The key stays in `seen_citekeys`, so its row is not pruned meanwhile.
def duplicated_citekeys(entries, bib_name: str) -> tuple[str, ...]:
    counts = Counter(entry["ID"] for entry in entries)
    duplicated = tuple(key for key, count in counts.items() if count > 1)
    for key in duplicated:
        events.report(
            f"  WARNING skipping citekey {key!r}: {counts[key]} entries in "
            f"{bib_name} share it, so none of them is synced -- "
            "this project never guesses which paper a citekey means. Give each "
            "entry its own key in your reference manager, re-export, and re-run sync."
        )
    return duplicated


def unfilenameable_citekeys(entries, duplicated, earlier) -> tuple[str, ...]:
    """Checked first: such a key would fail much later as an OSError, or write outside content/.
    Duplicated keys are already reported. `earlier` maps a key to the spelling an earlier version
    stored it under, so the warning can name the row that is kept meanwhile.
    """
    twins = _case_twins(entry["ID"] for entry in entries)
    keys = [entry["ID"] for entry in entries if entry["ID"] not in duplicated]
    skipped = []
    for key in keys:
        problem = citekey_problem(key) or _case_problem(key, twins)
        if problem is None:
            continue
        skipped.append(key)
        events.report(
            f"  WARNING skipping citekey {key!r}: {problem}. "
            "It is used directly as a filename (content/parsed/<citekey>.txt "
            "and the enrichment layer's own outputs), and this project never "
            "rewrites a citekey -- the bib file is the source of truth. "
            + _remedy(key, earlier.get(key))
        )
    return tuple(skipped)


# Every member of a group is skipped, never one picked, as with a duplicated key (#840).
def _case_twins(keys) -> dict[str, list[str]]:
    groups: dict[str, list[str]] = {}
    for key in dict.fromkeys(keys):
        if citekey_problem(key) is None:
            groups.setdefault(key.casefold(), []).append(key)
    return {folded: group for folded, group in groups.items() if len(group) > 1}


def _case_problem(key: str, twins: dict[str, list[str]]) -> str | None:
    others = [other for other in twins.get(key.casefold(), ()) if other != key]
    if not others:
        return None
    named = ", ".join(repr(other) for other in others)
    return (
        f"it differs only in letter case from {named}. On this file system both work today, "
        "but on Windows or macOS one paper's files would overwrite the other's"
    )


def _remedy(key: str, earlier: str | None) -> str:
    if earlier is None:
        return "Rename it in your reference manager, re-export, and re-run sync."
    return (
        f"An earlier version stored this entry as {earlier!r}, and that row is kept until you "
        f"rename the key: rename {key!r} in your reference manager, re-export, re-run sync, then "
        "run `draft dossier apply-renames` on each draft that cites it."
    )
