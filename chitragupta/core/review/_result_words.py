"""One sentence per filed report: what it counted, never what the count means. A zero keeps the
report's own caveat, since nothing found is not a clean bill (SOUL.md).
"""

from collections.abc import Callable

from chitragupta.core import config
from chitragupta.core.draft.authorship import PERSON
from chitragupta.core.review._authorship_render import AGENTS, NO_RUNS, RUN_OPEN
from chitragupta.core.review.verbatim_check._lexical_reach import LEXICAL_TIERS

OLDER = "Filed by an older version. Run it again."
NO_DATA = "The report's data file is missing. Run it again."
UNREAD = "The filed report was not read: {reason}."


def _n(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def _joined(*sentences: str) -> str:
    return " ".join(each for each in sentences if each)


def _provenance(_: dict, rows: list[dict]) -> str:
    unread = sum(1 for row in rows if row["note"] is not None)
    if not rows:
        return "No citation to check."
    if unread == len(rows):
        return _none_of(unread, "citation", "checked")
    tail = f", {unread} with no readable source text" if unread else ""
    return f"{_n(len(rows), 'citation')} checked{tail}."


def _none_of(count: int, noun: str, done: str) -> str:
    who = f"The only {noun}" if count == 1 else f"None of {count} {noun}s"
    return f"{who} could {'not ' if count == 1 else ''}be {done}."


def _support(report: dict, rows: list[dict]) -> str:
    scored, unscored = report["scored"], len(rows) - report["scored"]
    if not rows:
        return "No claim to score."
    if not scored:
        return _none_of(unscored, "claim", "scored")
    tail = f", {unscored} could not be" if unscored else ""
    return f"{_n(scored, 'claim')} scored{tail}."


# None: a report from before the draft's own quotations were read.
_PROSE_CAVEAT = {
    "digest": "A digest's copied words are for its Digest check.",
    None: "The quotations in the draft's own text were not looked at.",
}


def _quotation(report: dict, _: list[dict]) -> str:
    caveat = _PROSE_CAVEAT.get(report.get("prose_universe"), "")
    return _joined(_quotes(report), caveat)


def _quotes(report: dict) -> str:
    total, found, absent = report["quotes_total"], report["found"], report["absent"]
    unchecked = report["unverifiable"]
    if not total:
        return "No quote to check."
    if unchecked == total:
        return _none_of(total, "quote", "checked")
    if total == 1:
        return f"The only quote was {'' if found else 'not '}found in its source."
    where = " in their source"
    parts = [f"{found} found{where}"] if found else []
    parts += [f"{absent} not found{'' if found else where}"] if absent else []
    parts += [f"{unchecked} could not be checked"] if unchecked else []
    return f"{total} quotes: {', '.join(parts)}."


def _coverage(report: dict, _: list[dict]) -> str:
    total, cited = report["candidates_total"], report["cited_candidates_total"]
    if not total:
        return "Your searches found no paper."
    if total == 1:
        return f"The only paper your searches found is {'' if cited else 'not '}cited."
    head = f"{cited} of" if cited else "None of"
    verb = "are" if cited > 1 else "is"
    return f"{head} the {total} papers your searches found {verb} cited."


def _verbatim(report: dict, rows: list[dict]) -> str:
    gaps = [each for each in report["tiers_not_run"] if isinstance(each, dict)]
    wording = [gap for gap in gaps if gap.get("tier") in LEXICAL_TIERS]
    meaning = [gap for gap in gaps if gap not in wording]
    return _joined(
        _runs(rows, all(gap.get("partial") for gap in wording)),
        _limit(report, rows),
        _wording_gap(wording, rows),
        _meaning_gap(meaning),
    )


def _runs(rows: list[dict], compared: bool) -> str:
    restated = sum(1 for row in rows if row["tier"] == "embedding")
    runs = len(rows) - restated
    if not rows and not compared:
        return "No words were compared with a paper."
    shared = f"{_n(runs, 'run') if runs else 'No run'} of words shared with a paper"
    tail = f", and {_n(restated, 'passage')} close in meaning to one" if restated else ""
    return f"{shared}{tail}."


def _limit(report: dict, rows: list[dict]) -> str:
    limit, left_out = report["limit"], report["suppressed"]
    cut = limit is not None and len(rows) >= limit
    return _joined(
        f"The report stops at the {limit} longest." if cut else "",
        f"The allowlist left out {left_out} more." if left_out else "",
    )


def _wording_gap(gaps: list[dict], rows: list[dict]) -> str:
    if not gaps:
        return ""
    if all(gap.get("partial") for gap in gaps):
        return "The word-matching tiers did not compare everything."
    return "The word-matching tiers did not run." if rows else ""


def _meaning_gap(gaps: list[dict]) -> str:
    if not gaps:
        return ""
    if any(not gap.get("partial") for gap in gaps):
        return "The meaning-based tier did not run."
    if any(gap.get("earlier") for gap in gaps):
        return "The meaning-based tier did not run on this text."
    return "The meaning-based tier did not compare everything."


def _uncited(report: dict, _: list[dict]) -> str:
    total, uncited = report["sentences_total"], report["uncited"]
    unlisted = (
        "None is listed: uncited prose is ordinary in this genre."
        if uncited and report["standing"] == "ordinary"
        else ""
    )
    return _joined(_sentences(total, uncited), unlisted)


def _sentences(total: int, uncited: int) -> str:
    if not total:
        return "No sentence to check."
    if total == 1:
        return f"The only sentence cites {'nothing' if uncited else 'a paper'}."
    if not uncited:
        return f"Each of {total} sentences cites a paper."
    return f"{uncited} of {total} sentences {'cites' if uncited == 1 else 'cite'} nothing."


def _synthesis(report: dict, _: list[dict]) -> str:
    unit, single = report["unit"], report["single_source"]
    citing = single + report["multi_source"]
    whole = unit == "document"
    if not citing:
        return "The document cites no paper." if whole else f"No {unit} cites a paper."
    if citing == 1:
        who = "The document" if whole else f"The only citing {unit}"
        return f"{who} rests on {'one paper' if single else 'several papers'}."
    verb = "rest" if single > 1 else "rests"
    return f"{single or 'None'} of {citing} citing {unit}s {verb} on one paper."


_NO_NAME = "no name set"


def author(name: str, rows: list[dict]) -> str:
    """`person` in another machine's report is words recorded with no name, which are not this
    reader's even when this machine has no name set either.
    """
    if name == config.AUTHOR_ID and (name != PERSON or rows[0]["author"] == PERSON):
        return "you"
    return _NO_NAME if name == PERSON else name


def share(row: dict, rows: list[dict]) -> str:
    """A rounded 0 or 100 would deny an author who has a word in the draft."""
    if row["share"] == 0:
        return "under 1%"
    alone = sum(1 for each in rows if each["kept"]) == 1
    return "over 99%" if row["share"] == 100 and not alone else f"{row['share']}%"


def _authorship(report: dict, rows: list[dict]) -> str:
    named = [f"{author(row['author'], rows)} {share(row, rows)}" for row in rows if row["kept"]]
    if not named:
        return "Nothing to count."
    line = ", ".join(named)
    if line.startswith(("you ", f"{AGENTS} ", _NO_NAME)):
        line = line[0].upper() + line[1:]
    notes = [str(note) for note in report.get("notes") or ()]
    opened = RUN_OPEN.partition(":")[0]
    return _joined(
        f"{line}.",
        "No agent run is on record." if NO_RUNS in notes else "",
        "An agent run was open." if any(note.startswith(opened) for note in notes) else "",
    )


def _digest(report: dict, _: list[dict]) -> str:
    total, flagged = report["words_total"], report["words_flagged"]
    unchecked = report["words_unverifiable"]
    if not total:
        return "No prose to check."
    verb = "is" if flagged == 1 else "are"
    return _joined(
        f"{flagged} of {_n(total, 'word')} {verb} neither verified as copied nor supported by a "
        "source.",
        f"{unchecked} could not be checked." if unchecked else "",
    )


def _union(report: dict, rows: list[dict]) -> str:
    unchecked, unread = len(report["units_unchecked"]), len(report["includes_unresolved"])
    total = len(report["units_checked"]) + unchecked
    if not total:
        return "No unit to compare."
    outside = sum(1 for row in rows if row["status"] == "appeared")
    lost = len(rows) - outside
    head = f"{_n(lost, 'paper') if lost else 'No paper'} lost in assembly"
    head += f", {outside} cited outside any unit." if outside else "."
    not_compared = f"{unchecked} of {_n(total, 'unit')} {_was(unchecked)} not compared."
    if unchecked == total:
        head, not_compared = _none_of(total, "unit", "compared"), ""
    return _joined(
        head,
        not_compared if unchecked else "",
        f"{_n(unread, 'included file')} {_was(unread)} not read." if unread else "",
    )


def _was(count: int) -> str:
    return "was" if count == 1 else "were"


SENTENCES: dict[str, Callable[[dict, list[dict]], str]] = {
    "provenance": _provenance,
    "support": _support,
    "quotation": _quotation,
    "coverage": _coverage,
    "verbatim": _verbatim,
    "uncited": _uncited,
    "synthesis": _synthesis,
    "authorship": _authorship,
    "digest": _digest,
    "union": _union,
}
