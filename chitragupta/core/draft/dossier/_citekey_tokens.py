"""The citekeys a dossier's own files hold, backticked or `@`-prefixed."""

import re

from chitragupta.core.markup import _pandoc_cites


# Backticked or `@`-prefixed, starting with a letter, with at least one run of `_`/`:`/`-`
# separators. The run is `+` because BibTeX can collapse a hyphenated word into a doubled hyphen.
# No trailing year is required.
# This set is also differenced to find keys that *left* the ledger, where an invented key becomes a
# false broken citation; the separator requirement is the only thing holding that line.
_KEY = r"[A-Za-z][A-Za-z0-9]*(?:[_:-]+[A-Za-z0-9]+)+"


_CITEKEY_TOKEN = re.compile(rf"`({_KEY})`|@({_KEY})")


# Without the separator requirement, for reference-manager keys `_KEY` cannot see. Safe only
# because it is read alongside a *known* set of ledger citekeys, and only as an addition to the
# strict scan.
_LOOSE_KEY = _pandoc_cites.PANDOC_KEY


_LOOSE_CITEKEY_TOKEN = re.compile(rf"`({_LOOSE_KEY})`|@({_LOOSE_KEY})")


def _citekeys(text: str, known: "set[str] | None" = None) -> list[str]:
    """In order. Pass `known` (the ledger's citekeys) on any path that differences against that
    ledger. A union of both scans, never a filtered loose scan: the loose grammar reads a key
    followed by `.v2` as one token, which would lose the strict match inside it.
    """
    strict = [backticked or at_form for backticked, at_form in _CITEKEY_TOKEN.findall(text)]
    if known is None:
        return strict
    seen = set(strict)
    found = list(strict)
    for backticked, at_form in _LOOSE_CITEKEY_TOKEN.findall(text):
        token = backticked or at_form
        if token in known and token not in seen:
            seen.add(token)
            found.append(token)
    return found
