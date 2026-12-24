"""bibtexparser 1.x's LaTeX-to-Unicode decoding, vendored: v2's pylatexenc middleware changes real
field values, which reach the ledger and every reference list. Tests pin 1.4.4's output. The pairs
in `bib_latex_table.json` keep their order: the first match wins.

Copyright (c) 2012-2018, Francois Boulogne and the python-bibtexparser contributors. Used under the
BSD-3-Clause option of bibtexparser 1.x's LGPLv3-or-BSD dual licence: redistributions of source code
must retain this copyright notice, and the name of the author may not be used to endorse or promote
products derived from this software without specific prior written permission. THIS SOFTWARE IS
PROVIDED BY THE AUTHOR "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES ARE DISCLAIMED.
"""

import functools
import itertools
import json
import unicodedata
from pathlib import Path

TABLE_PATH = Path(__file__).with_name("bib_latex_table.json")


@functools.cache
def _tables() -> dict[str, list[tuple[str, str]]]:
    """Read lazily, so importing `bib_reader` for its dataclasses never pays for the parse."""
    raw = json.loads(TABLE_PATH.read_text(encoding="utf-8"))
    return {name: [tuple(pair) for pair in pairs] for name, pairs in raw.items() if name[0] != "_"}


def _replace_latex(string: str, latex: str, unicod: str) -> str:
    """A combining accent lands *after* the character that follows its LaTeX form, and is dropped at
    the very end of the string: 1.x's rule.
    """
    if latex not in string:
        return string
    if not unicodedata.combining(unicod):
        return string.replace(latex, unicod)
    # Searched afresh after each replacement, unlike 1.x, whose stale spans misplaced a repeat.
    at = string.find(latex)
    while at != -1:
        j = at + len(latex)
        if j < len(string):
            string = "".join([string[:at], string[j], unicod, string[(j + 1) :]])
            at = string.find(latex, at + 2)
        else:
            string = string[:at]
            at = -1
    return string


def _replace_all_latex(string: str, replacements) -> str:
    for unicod, latex in replacements:
        string = _replace_latex(string, latex.rstrip(), unicod)
    return string


def latex_to_unicode(string: str) -> str:
    """NFC-normalised, with every brace removed, escaped ones included: 1.x's output is the
    contract.
    """
    tables = _tables()
    if "\\" in string or "{" in string:
        string = _replace_all_latex(
            string,
            itertools.chain(tables["unicode_to_crappy_latex1"], tables["unicode_to_latex"]),
        )
    string = string.replace("{", "").replace("}", "")
    if "\\" in string or "{" in string:
        string = _replace_all_latex(string, tables["unicode_to_crappy_latex2"])
    return unicodedata.normalize("NFC", string)
