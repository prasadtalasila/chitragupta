"""What the exact and skip-gram tiers could not read, as `tiers_not_run` entries: a source whose
parsed text is gone, and draft wording in letters the tokenizer drops. Without these an empty scan
would read as a checked draft.
"""

from chitragupta.core.overlap_index_ledger import parsed_reach

LEXICAL_TIERS = ("exact", "skip-gram")

# The tokenizer reads a-z and 0-9 only; at this share of other letters a clean result is worth a
# caveat, below it (a name's accent, a Greek symbol) it is not.
UNREAD_SHARE = 0.2

_NAMED = 3

_REMEDY = "restore `content/parsed/`, or re-parse with `chitragupta corpus sync --reparse`"


def _corpus_gap() -> tuple[str, bool] | None:
    parsed, missing = parsed_reach()
    if not parsed:
        return (
            "the ledger holds no parsed source, so there was no text to compare the draft "
            "against -- run `chitragupta corpus sync`",
            False,
        )
    if not missing:
        return None
    if len(missing) == parsed:
        noun = "source has" if parsed == 1 else "sources has"
        return (
            f"none of the ledger's {parsed} parsed {noun} its text on disk, so nothing was "
            f"compared -- {_REMEDY}",
            False,
        )
    named = ", ".join(missing[:_NAMED])
    if len(missing) > _NAMED:
        named += f" and {len(missing) - _NAMED} more"
    return (
        f"{len(missing)} of the ledger's {parsed} parsed sources have no text on disk "
        f"({named}), so the draft was not compared against them -- {_REMEDY}",
        True,
    )


def _script_gap(text: str, read_any: bool) -> tuple[str, bool] | None:
    letters = [ch for ch in text if ch.isalpha()]
    unread = sum(1 for ch in letters if not ("a" <= ch.lower() <= "z" and ch.isascii()))
    if not letters or unread / len(letters) < UNREAD_SHARE:
        return None
    share = round(100 * unread / len(letters))
    return (
        f"{share}% of the draft's letters are outside a-z, which these tiers do not read, so "
        "wording in them was not compared",
        read_any,
    )


def not_run(text: str, read_any: bool) -> list[dict]:
    """One entry per lexical tier per gap. `read_any`: the draft gave the tiers any word at all."""
    gaps = [gap for gap in (_corpus_gap(), _script_gap(text, read_any)) if gap is not None]
    return [
        {"tier": tier, "reason": reason, "partial": partial}
        for reason, partial in gaps
        for tier in LEXICAL_TIERS
    ]
