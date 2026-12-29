"""What each aid's filed report must hold for its sentence and findings to be read from it. A report
of an older release lacks a field, and half-reading one would state a count it does not hold.
"""

_TEXT = (str, type(None))
_LINE = (int, type(None))

# aid -> the report's own fields, the list its rows are in, and what each row holds.
_SHAPES: dict[str, tuple[dict, str, dict]] = {
    "provenance": (
        {},
        "findings",
        {"id": str, "line": int, "citekey": str, "claim": str, "band": str, "note": _TEXT}
        | {"passage": (dict, type(None))},
    ),
    "support": (
        {"scored": int},
        "findings",
        {"id": str, "line": int, "citekey": str, "claim": str, "score": (int, float)}
        | {"note": _TEXT},
    ),
    "quotation": (
        {"quotes_total": int, "found": int, "absent": int, "unverifiable": int} | {"quotes": list},
        "findings",
        {"id": str, "citekey": str, "quote": str, "near_miss_page": _LINE}
        | {"near_miss_score": (int, float)},
    ),
    "coverage": (
        {"queries": list, "k": int, "candidates_total": int, "cited_candidates_total": int},
        "findings",
        {"id": str, "citekey": str, "title": _TEXT, "status": str},
    ),
    "verbatim": (
        {"min_run": int, "limit": _LINE, "suppressed": int, "tiers_not_run": list},
        "findings",
        {"id": str, "line": int, "citekey": str, "draft_text": str, "tier": str}
        | {"span_words": int, "matched_words": int, "score": (int, float, type(None))}
        | {"page": int, "end_page": int, "cites_source": bool, "quoted": bool},
    ),
    "uncited": (
        {"standing": str, "sentences_total": int, "uncited": int},
        "findings",
        {"id": str, "section": _TEXT, "line": int, "sentence": str, "block_cites": bool},
    ),
    "synthesis": (
        {"unit": str, "single_source": int, "multi_source": int},
        "findings",
        {"id": str, "kind": str, "line": int, "unit": str, "citekeys": list, "declared": _TEXT}
        | {"longest_run": int},
    ),
    "authorship": (
        {},
        "rows",
        dict.fromkeys(("words", "equations", "code", "figures", "kept", "share", "declared"), int)
        | {"author": str},
    ),
    "figure": ({"figures": list}, "findings", {"figure": str, "kind": str}),
    "digest": (
        {"words_total": int, "words_own": int, "words_unverifiable": int},
        "items",
        {"id": str, "class": str, "section": _TEXT, "citekeys": list, "line": int}
        | {"summary": str, "detail": dict},
    ),
    "union": (
        {"units_checked": list, "units_unchecked": list, "includes_unresolved": list}
        | {"appeared_determinable": bool},
        "findings",
        {"id": str, "citekey": str, "status": str, "units": list},
    ),
    "reader": (
        {"parts": list},
        "findings",
        dict.fromkeys(("id", "kind", "card", "place", "quote", "why", "fix"), str)
        | {"line": int, "span": dict, "nth": _LINE, "section": _TEXT, "term": _TEXT, "rule": _TEXT},
    ),
}


# The quotes the report could not check are among all it looked at, not among its findings.
_QUOTE = {"id": str, "citekey": str, "verdict": str, "reason": _TEXT, "index": int, "of": int}


def holds(data: object, fields: dict) -> bool:
    return isinstance(data, dict) and all(
        name in data and isinstance(data[name], kind) for name, kind in fields.items()
    )


def rows(aid: str, report: dict) -> list[dict] | None:
    """The report's rows in its own order; None when it lacks what its sentence needs."""
    fields, name, row = _SHAPES[aid]
    if not holds(report, {**fields, name: list}):
        return None
    if aid == "quotation" and not all(holds(each, _QUOTE) for each in report["quotes"]):
        return None
    found = report[name]
    return found if all(holds(each, row) for each in found) else None


def needed(aid: str) -> list[str]:
    fields, name, _ = _SHAPES[aid]
    return [*fields, name]
