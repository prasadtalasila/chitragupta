"""One sentence per filed report: what it counted, never what the count means. A zero keeps the
report's own caveat, since nothing found is not a clean bill (SOUL.md).
"""

from collections.abc import Callable

from chitragupta.core import config
from chitragupta.core.draft.authorship import PERSON
from chitragupta.core.review._authorship_render import AGENTS, NO_RUNS, RUN_OPEN
from chitragupta.core.review.results_view._digest import digest
from chitragupta.core.review.results_view._figure import figure
from chitragupta.core.review.results_view._phrases import joined, none_of, top, was
from chitragupta.core.review.results_view._reader import reader
from chitragupta.core.review.results_view._verbatim import verbatim
from chitragupta.core.wording import counted

OLDER = "Filed by an older version. Run it again."
NO_DATA = "The report's data file is missing. Run it again."
UNREAD = "The filed report was not read: {reason}."


def _provenance(_: dict, rows: list[dict]) -> str:
    unread = sum(1 for row in rows if row["note"] is not None)
    if not rows:
        return "No citation to check."
    if unread == len(rows):
        return none_of(unread, "citation", "checked")
    if unread:
        return f"{counted(len(rows), 'citation')} looked at, {unread} with no readable source text."
    return f"{counted(len(rows), 'citation')} checked."


def _support(report: dict, rows: list[dict]) -> str:
    scored, unscored = report["scored"], len(rows) - report["scored"]
    if not rows:
        return "No claim to score."
    if not scored:
        return none_of(unscored, "claim", "scored")
    tail = f", {unscored} could not be" if unscored else ""
    return f"{counted(scored, 'claim')} scored{tail}."


# None: a report from before the draft's own quotations were read.
_PROSE_CAVEAT = {
    "digest": "A digest's copied words are for its Digest check.",
    None: "The quotations in the draft's own text were not looked at.",
}


def _quotation(report: dict, _: list[dict]) -> str:
    caveat = _PROSE_CAVEAT.get(report.get("prose_universe"), "")
    return joined(_quotes(report), caveat)


def _quotes(report: dict) -> str:
    total, found, absent = report["quotes_total"], report["found"], report["absent"]
    unchecked = report["unverifiable"]
    if not total:
        return "No quote to check."
    if unchecked == total:
        return none_of(total, "quote", "checked")
    if total == 1:
        return f"The only quote was {'' if found else 'not '}found in its source."
    where = " in their source"
    parts = [f"{found} found{where}"] if found else []
    parts += [f"{absent} not found{'' if found else where}"] if absent else []
    parts += [f"{unchecked} could not be checked"] if unchecked else []
    return f"{total} quotes: {', '.join(parts)}."


def _coverage(report: dict, _: list[dict]) -> str:
    """The aid runs the recorded searches again to its own depth, so the papers it holds are not
    all that the author's searches found.
    """
    total, cited, k = report["candidates_total"], report["cited_candidates_total"], report["k"]
    several = len(report["queries"]) > 1
    head = f"{'Together, the' if several else 'The'} {top(k).removeprefix('the ')} of "
    head += f"{'each' if several else 'the'} search {'gives' if k == 1 else 'give'}"
    if not total:
        return f"{head} no paper."
    if total == 1:
        return f"{head} 1 paper; it is {'' if cited else 'not '}cited."
    which = "all are" if cited == total else f"{cited} are" if cited > 1 else "1 is"
    papers = "different papers" if several else "papers"
    return f"{head} {total} {papers}; {which if cited else 'none is'} cited."


def _uncited(report: dict, _: list[dict]) -> str:
    total, uncited = report["sentences_total"], report["uncited"]
    unlisted = (
        "None is listed: uncited prose is ordinary in this genre."
        if uncited and report["standing"] == "ordinary"
        else ""
    )
    return joined(_sentences(total, uncited), unlisted)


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
    return joined(
        f"{line}.",
        "No agent run is on record." if NO_RUNS in notes else "",
        "An agent run was open." if any(note.startswith(opened) for note in notes) else "",
    )


_PIECE = "chapter or section"


def _union(report: dict, rows: list[dict]) -> str:
    unchecked, unread = len(report["units_unchecked"]), len(report["includes_unresolved"])
    total = len(report["units_checked"]) + unchecked
    if not total:
        return f"No {_PIECE} to compare."
    return joined(
        "" if unchecked == total else _assembled(rows, unchecked, in_doubt(report)),
        _not_compared(unchecked, total, report["appeared_determinable"]),
        f"{counted(unread, 'included file')} {was(unread)} not read." if unread else "",
    )


def in_doubt(report: dict) -> bool:
    """An included part that was not compared, or a file that was not read, may cite a paper the
    report calls dropped.
    """
    held = any(part.get("included") for part in report["units_unchecked"])
    return held or bool(report["includes_unresolved"])


def _assembled(rows: list[dict], unchecked: int, doubt: bool) -> str:
    outside = sum(1 for row in rows if row["status"] == "appeared")
    lost = len(rows) - outside
    if not lost and unchecked:
        return "No paper is known to be lost in assembly."
    if lost and doubt:
        return joined(
            f"{counted(lost, 'paper')} may be lost in assembly, or be in a part of the book not "
            "compared or read.",
            f"{outside} {'is' if outside == 1 else 'are'} cited outside any {_PIECE}."
            if outside
            else "",
        )
    head = f"{counted(lost, 'paper') if lost else 'No paper'} lost in assembly"
    return head + (f", {outside} cited outside any {_PIECE}." if outside else ".")


def _not_compared(unchecked: int, total: int, determined: bool) -> str:
    whole = f"{total} chapters or sections"
    if unchecked == total:
        return (
            none_of(1, _PIECE, "compared") if total == 1 else f"None of {whole} could be compared."
        )
    if not unchecked:
        return ""
    tail = "" if determined else ", so papers cited outside them could not be worked out"
    return f"{unchecked} of {whole} {was(unchecked)} not compared{tail}."


SENTENCES: dict[str, Callable[[dict, list[dict]], str]] = {
    "provenance": _provenance,
    "support": _support,
    "quotation": _quotation,
    "coverage": _coverage,
    "verbatim": verbatim,
    "uncited": _uncited,
    "synthesis": _synthesis,
    "authorship": _authorship,
    "figure": figure,
    "digest": digest,
    "union": _union,
    "reader": reader,
}
