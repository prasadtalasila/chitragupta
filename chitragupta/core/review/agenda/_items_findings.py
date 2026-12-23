"""Item extractors reading the other aids' `.json` and `style_check`'s findings. `synthesis` and
`figure` are read but produce no items.
"""

import re

from chitragupta.core.draft.dossier._sections import Section
from chitragupta.core.review._quotation_render import which
from chitragupta.core.review.agenda._identity import item_id, section_anchor
from chitragupta.core.review.agenda._items import Item
from chitragupta.core.review.agenda._sources import AidSource, StyleSource


def _shown(text: str, limit: "int | None" = None) -> str:
    r"""One inert line: the report's pdf goes through pandoc's `raw_tex` reader, which passes a bare
    `\word` to LaTeX (#1405).
    """
    text = " ".join(text.split())[:limit]
    if not text:
        return ""
    fence = "`" * (max((len(run) for run in re.findall("`+", text)), default=0) + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{fence}{pad}{text}{pad}{fence}"


def verbatim_run_items(source: AidSource, sections: list[Section]) -> list[Item]:
    """`severity == "short"` is unattended; `"long"` is surfaced (#129); `"quoted"` is excluded."""
    if not source.available:
        return []
    items = []
    for finding in source.data.get("findings", []):
        severity = finding.get("severity")
        if severity not in ("long", "short"):
            continue
        line = finding.get("line")
        section = section_anchor(sections, line)
        span = finding.get("fragment") or finding.get("draft_text") or finding.get("id", "")
        citekey = finding.get("citekey")
        # `span_words`, plus `matched_words` when they differ: matched words alone describe a
        # gapped match as shorter than `--min-run`. Reads filed JSON only, tolerating partial
        # payloads, so an agenda builds without the aid importable.
        words = finding.get("span_words", "?")
        matched = finding.get("matched_words", "?")
        tier = finding.get("tier")
        items.append(
            Item(
                id=item_id("verbatim", "verbatim-run", section, citekey, span),
                cls="verbatim-run",
                section=section,
                citekey=citekey,
                line=line,
                # `short` and a deterministic tier: `_bucket` ignores `tier`, and a similarity
                # score must never authorise `agenda-reviser` to edit a passage (#500). A run
                # mostly of proper `names` is a person's judgement (#1187).
                unattended=(
                    severity == "short" and tier != "embedding" and not finding.get("names", False)
                ),
                summary=_run_summary(tier, words, matched, citekey),
                detail={"severity": severity, "verbatim_id": finding.get("id")},
                # `draft_text`, not the hashed `fragment`: only the former is
                # `draft[char_start:char_end]`.
                span=finding.get("draft_text") or None,
            )
        )
    return items


def _run_summary(tier: str | None, words, matched, citekey: str | None) -> str:
    """Only the exact tier is a "verbatim run"; calling a restatement one overclaims. A report
    predating `tier` falls back to the neutral "run".
    """
    kind = {
        "exact": "verbatim run",
        "skip-gram": "skip-gram match",
        "embedding": "embedding-tier alignment",
    }.get(tier, "run")
    return (
        f"{words}-word {kind}"
        + (f" citing `{citekey}`" if citekey else "")
        + (f", {matched} matched" if matched != words else "")
    )


def _live_occurrences(finding: dict) -> "list[dict] | None":
    """`None` for a finding filed without occurrences (an older payload), which is read as it
    stands.
    """
    occurrences = finding.get("occurrences")
    if occurrences is None:
        return None
    return [o for o in occurrences if not o.get("dismissed")]


def prose_items(source: StyleSource, sections: list[Section]) -> list[Item]:
    """A `line` of 0 (acronym-drift) is treated as None. Unattended (#421), as there is no
    evidential claim to misrepresent, except a finding marked `repair="review"` (#836), whose right
    repair may be to leave it.
    """
    if not source.available or source.data is None:
        return []
    items = []
    for finding in source.data.get("findings", []):
        live = _live_occurrences(finding)
        if live == []:
            continue
        section = section_anchor(sections, finding.get("line") or None)
        line = (live[0]["line"] if live else finding.get("line")) or None
        count = len(live) if live else finding.get("count", 1)
        detail = {
            "message": finding.get("message"),
            "severity": finding.get("severity"),
            "count": count if live else finding.get("count"),
        }
        if live:
            detail["occurrences"] = [{"id": o["id"], "line": o["line"]} for o in live]
        span = f"{finding.get('rule', '')}\x00{finding.get('match', '')}"
        items.append(
            Item(
                id=item_id("style_check", "prose", section, None, span),
                cls="prose",
                section=section,
                citekey=None,
                line=line,
                unattended=finding.get("repair", "edit") == "edit",
                summary=f"{finding.get('rule')}: {_shown(finding.get('match') or '')} ({count}x)",
                detail=detail,
                # Vale's `Match` alone: the id hashes the rule and the match, not draft text.
                span=finding.get("match") or None,
            )
        )
    return items


def unsupported_claim_items(source: AidSource, sections: list[Section]) -> list[Item]:
    """Every provenance finding except `band == "supported"`."""
    if not source.available:
        return []
    items = []
    for finding in source.data.get("findings", []):
        if finding.get("band") == "supported":
            continue
        line = finding.get("line")
        section = section_anchor(sections, line)
        claim = finding.get("claim", "")
        citekey = finding.get("citekey")
        items.append(
            Item(
                id=item_id("provenance", "unsupported-claim", section, citekey, claim),
                cls="unsupported-claim",
                section=section,
                citekey=citekey,
                line=line,
                unattended=False,
                summary=f"`[@{citekey}]` scores {finding.get('band')}: {_shown(claim, 80)}",
                detail={
                    "band": finding.get("band"),
                    "score": finding.get("score"),
                    "claim": claim,
                    "provenance_id": finding.get("id"),
                },
            )
        )
    return items


def claim_support_items(source: AidSource, sections: list[Section]) -> list[Item]:
    """Only what the entailer scored. Unfiltered by design: a cutoff would claim a precision this
    corpus lacks. The summary says the score is no verdict, since an item is read without the
    standalone report's caveat.
    """
    if not source.available:
        return []
    items = []
    for finding in source.data.get("findings", []):
        if finding.get("note") is not None:
            continue
        line = finding.get("line")
        section = section_anchor(sections, line)
        claim = finding.get("claim", "")
        citekey = finding.get("citekey")
        score = finding.get("score")
        items.append(
            Item(
                id=item_id("support", "claim-support", section, citekey, claim),
                cls="claim-support",
                section=section,
                citekey=citekey,
                line=line,
                unattended=False,
                summary=f"`[@{citekey}]` entailment score {score:.0%} "
                f"(not a verdict): {_shown(claim, 80)}",
                detail={"score": score, "claim": claim, "support_id": finding.get("id")},
            )
        )
    return items


def uncited_claim_items(source: AidSource, sections: list[Section]) -> list[Item]:
    if not source.available:
        return []
    items = []
    for finding in source.data.get("findings", []):
        line = finding.get("line")
        section = section_anchor(sections, line)
        sentence = finding.get("sentence", "")
        items.append(
            Item(
                id=item_id("uncited", "uncited-claim", section, None, sentence),
                cls="uncited-claim",
                section=section,
                citekey=None,
                line=line,
                unattended=False,
                summary=_shown(sentence, 80),
                detail={"block_cites": finding.get("block_cites"), "uncited_id": finding.get("id")},
            )
        )
    return items


def misquoted_items(source: AidSource) -> list[Item]:
    """`unverifiable` is a parse limit, never a finding. No line and no unattended repair: a dossier
    quote lives in `evidence.md`, which `agenda-reviser` cannot edit, and a prose quote's repair
    means rereading the source.
    """
    if not source.available:
        return []
    items = []
    for finding in source.data.get("findings", []):
        citekey = finding.get("citekey")
        quote = finding.get("quote", "")
        # `.get`: an older report has no `index`/`of`.
        position = which(finding.get("index", 1), finding.get("of", 1))
        if finding.get("origin") == "prose":
            position = " in the draft's prose"
        items.append(
            Item(
                id=item_id("quotation", "misquoted", None, citekey, quote),
                cls="misquoted",
                section=None,
                citekey=citekey,
                line=None,
                unattended=False,
                summary=f"`[@{citekey}]`'s quoted span{position} was not found in its source: "
                f"{_shown(quote, 80)}",
                detail={
                    "near_miss_page": finding.get("near_miss_page"),
                    "near_miss_score": finding.get("near_miss_score"),
                    "quotation_id": finding.get("id"),
                },
            )
        )
    return items
