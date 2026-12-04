"""The quotation report's JSON payload, the Markdown that `--write` files
under `content/review/` from it, and the `finding_id` both the payload and
`quotation.findings()` key on.

Absent findings lead: they answer the reader's one question. Confirmed
and unverifiable counts still print, since "nineteen checked, all clean"
and "nineteen not checked" differ; the `- Universe:` line says whether
there was a dossier and a quote to check at all (#838), and `- Prose
universe:` the same for the draft's own quotations, listed after.
"""

import hashlib
from pathlib import Path

from chitragupta.core import review

_NOT_A_VERDICT = (
    "A span reported absent is evidence for a human judgement, never proof "
    "of a fabrication: it may equally be a quotation this parse of the "
    "source cannot represent."
)


def _tally(payload) -> list[str]:
    return [
        f"- Quotes checked: {payload['quotes_total']}",
        f"- Confirmed in the cited source: {payload['found']}",
        f"- Absent from the cited source: {payload['absent']}",
        f"- Not checkable from this parse: {payload['unverifiable']}",
    ]


def which(index: int, of: int) -> str:
    """The ` (quote N of M)` suffix for a block with several quotes, so two
    quotes from one source never print as one line (#1174)."""
    return f" (quote {index} of {of})" if of > 1 else ""


def _key(checked) -> str:
    return f"`{checked['citekey']}`{which(checked['index'], checked['of'])}"


def _where(checked) -> str:
    """The page or pages a confirmed span sits on, and how it matched."""
    pages = ", ".join(f"p.{page}" for page in checked["pages"]) or "page unknown"
    return f"{pages} ({checked['tier']})"


def _near(finding) -> str:
    if finding["near_miss_page"] is None:
        return "its words appear on no page of this source"
    return (
        f"its distinctive words concentrate on p.{finding['near_miss_page']} "
        f"({finding['near_miss_score']:.0%})"
    )


def _finding_lines(found: list) -> list[str]:
    out = []
    for finding in found:
        out += [
            f"### {_key(finding)}",
            "",
            f"> {finding['quote']}",
            "",
            f"Not found verbatim; {_near(finding)}.",
            "",
        ]
    return out


def _of(quotes: list, verdict: str) -> list:
    return [quote for quote in quotes if quote["verdict"] == verdict]


def _confirmed_lines(quotes: list) -> list[str]:
    return [f"- {_key(c)} -- {_where(c)}" for c in _of(quotes, "found")]


def _skipped_lines(quotes: list) -> list[str]:
    return [f"- {_key(c)} -- {c['reason']}" for c in _of(quotes, "unverifiable")]


_EMPTY = {
    "no-dossier": [
        "No dossier for this draft, so there is no `quote:` to check.",
        "",
        "A draft outside `content/drafts/`, or one no genre skill wrote a "
        "dossier for, has no `quote:` to read. It is not a clean bill of health.",
    ],
    "no-quotes": [
        "No `quote:` in this draft's dossier, so there is nothing to check.",
        "",
        "That is the expected answer for a dossier written before A2's "
        "`claim:`/`quote:` contract, and for any genre that captures no "
        "deliberate quotation. It is not a clean bill of health.",
    ],
}

_PROSE_EMPTY = {
    "no-prose-quotes": "The draft quotes no span of four or more words in a "
    "sentence that cites, so no prose quotation was checked.",
    "digest": "A digest's copied text is checked by `review digest`, not here.",
}

_ALL_IN_DOSSIER = (
    "Every prose quotation repeats a dossier `quote:` of a key it cites, "
    "so it is reported above under the dossier."
)


def _clean(quotes: list) -> list[str]:
    """The no-absent-span paragraph, which must not claim an unchecked
    quote was found."""
    skipped = len(_of(quotes, "unverifiable"))
    if not skipped:
        return ["Every checked quote was found in its cited source."]
    found = len(_of(quotes, "found"))
    return [f"None was absent; {found} found, {skipped} could not be checked from this parse."]


def _origin(items: list, origin: str) -> list:
    # `.get`: a report filed before prose quotations has no `origin`.
    return [item for item in items if item.get("origin", "dossier") == origin]


def _dossier_lines(payload) -> list[str]:
    if payload["universe"] in _EMPTY:
        return _EMPTY[payload["universe"]] + [""]
    quotes = _origin(payload["quotes"], "dossier")
    found = _origin(payload["findings"], "dossier")
    if found:
        out = ["## Absent from the source they cite", ""] + _finding_lines(found)
    else:
        out = ["## No absent span", ""] + _clean(quotes) + [""]
    for title, lines in (
        ("Confirmed", _confirmed_lines(quotes)),
        ("Not checkable from this parse", _skipped_lines(quotes)),
    ):
        if lines:
            out += [f"## {title}", ""] + lines + [""]
    return out


def _prose_lines(payload) -> list[str]:
    """The draft's own quotations, after the dossier's."""
    out = ["## Prose quotations", ""]
    if payload["prose_universe"] in _PROSE_EMPTY:
        return out + [_PROSE_EMPTY[payload["prose_universe"]], ""]
    quotes = _origin(payload["quotes"], "prose")
    if not quotes:
        return out + [_ALL_IN_DOSSIER, ""]
    found = _origin(payload["findings"], "prose")
    if not found:
        out += _clean(quotes) + [""]
    out += _finding_lines(found)
    for title, lines in (
        ("Confirmed", _confirmed_lines(quotes)),
        ("Not checkable from this parse", _skipped_lines(quotes)),
    ):
        if lines:
            out += [f"{title}:", ""] + lines + [""]
    return out


def body(payload) -> list[str]:
    """Everything below the header, shared by the filed Markdown and the
    printed text. The universe line leads, so `grep '^- Universe:'` tells
    #838's three zero-findings cases apart."""
    out = [
        f"- Universe: `{payload['universe']}`",
        f"- Prose universe: `{payload['prose_universe']}`",
    ]
    if payload["quotes_total"]:
        out += _tally(payload) + ["", _NOT_A_VERDICT]
    return out + [""] + _dossier_lines(payload) + _prose_lines(payload)


def render_markdown(payload) -> str:
    header = review.header(Path(payload["draft"]), "quotation", payload["command"])
    return "\n".join(header + body(payload)) + "\n"


def finding_id(citekey: str, quote: str) -> str:
    """A finding's name, stable across runs and position-free.

    Keyed on (citekey, quote), the pair whose truth is in question: any
    quote edit, a typo fix included, is a new unchecked assertion, and
    keying on the citekey alone would let a repaired quote read as resolved
    (R2).
    """
    return hashlib.sha256(f"{citekey}\n{quote}".encode()).hexdigest()[:12]


def quotation_payload(report, command: str, found: list[dict]) -> dict:
    """The same verdicts the report prints, as data. Every checked quote
    appears, with its tier, and `universe` separates "no dossier", "no
    quote" and "checked" when all have zero findings (#838).
    """
    payload = review.envelope(report.draft, "quotation", command)
    payload.update(
        {
            "universe": report.universe,
            "prose_universe": report.prose_universe,
            "quotes_total": len(report.checked),
            "found": len(report.of("found")),
            "absent": len(report.of("absent")),
            "unverifiable": len(report.of("unverifiable")),
            "quotes": [
                {
                    "id": finding_id(c.citekey, c.quote),
                    "citekey": c.citekey,
                    "verdict": c.verdict,
                    "tier": c.tier,
                    "pages": c.pages,
                    "reason": c.reason,
                    "index": c.index,
                    "of": c.of,
                    "origin": c.origin,
                }
                for c in report.checked
            ],
            "findings": found,
        }
    )
    return payload
