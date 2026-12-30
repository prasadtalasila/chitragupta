"""A read-through as Markdown, and the card with what earlier chapters taught as the reader starts
from.
"""

from collections import Counter
from collections.abc import Mapping
from datetime import datetime

from chitragupta.core import review
from chitragupta.core.profile.cards import DRAFT_READER, OWN_TITLE
from chitragupta.core.review._reader_checks import ReaderFinding
from chitragupta.core.review._known import Known, KnownWord
from chitragupta.core.review._reader_report import Part, ReaderReport, ReaderState
from chitragupta.core.review._reader_settled import Settled
from chitragupta.core.review._report_parts import inert
from chitragupta.core.review._taught import Taught
from chitragupta.core.wording import counted

STALE = {
    "card gone": "its card is gone",
    "card unreadable": "its card cannot be used",
    "draft": "the draft changed since",
    "card": "the card changed since",
    "reader": "the draft's reader changed since",
    "earlier chapters": "what the earlier chapters teach changed since",
}


def counts(name: str, shown: Mapping) -> str:
    """`shown`: a `reader.Shown`."""
    open_, closed = Counter(), 0
    for found in shown["findings"]:
        if found["card"] != name or found["id"] in shown["gone"]:
            continue
        if found["id"] in shown["settled"]:
            closed += 1
        else:
            open_[found["kind"]] += 1
    said = f"{open_['wording']} wording, {counted(open_['correction'], 'correction')}"
    return f"{said}, {closed} settled" if closed else said


def _nth(number: int) -> str:
    if number == 1:
        return ""
    ending = "th" if number % 100 in (11, 12, 13) else {1: "st", 2: "nd", 3: "rd"}.get(number % 10)
    return f" ({number}{ending or 'th'})"


def _what(part: Part) -> str:
    read = "the whole draft"
    if part["section"] is not None:
        read = f"the section {inert(part['section'])}{_nth(part['nth'] or 1)}"
    return f"{read}, read alone" if part["alone"] else read


def _why(settled: Settled) -> str:
    if settled["by"] == "chapter":
        return f"known since {inert(settled['title'])}"
    if settled["by"] == "card":
        return "the card lists the term under Use freely"
    return "the reader knows the term" if settled["by"] else "dismissed"


def _finding(found: ReaderFinding, settled: Settled | None) -> list[str]:
    about = f", {inert(found['term'])}" if found["term"] else ""
    about += " in another sense" if found["sense"] else ""
    lines = [f"- **line {found['line']}** ({inert(found['id'])}{about})"]
    if settled is not None:
        return [f"{lines[0]}: {_why(settled)}"]
    lines += [f"  > {inert(found['quote'])}", "", f"  {inert(found['why'])}", ""]
    if found["rule"]:
        lines += [f"  The card: {inert(found['rule'])}", ""]
    return [*lines, f"  Instead: {inert(found['fix'])}", ""]


def _list(title: str, found: list[list[str]]) -> list[str]:
    return [f"### {title}", "", *(line for each in found for line in each), ""] if found else []


def _card(state: ReaderState, shown: Mapping) -> list[str]:
    name = state["card"]
    parts = "; ".join(_what(part) for part in shown["parts"] if part["card"] == name)
    lines = [
        f"## {OWN_TITLE if name == DRAFT_READER else name}",
        "",
        f"Read: {parts}. {counts(name, shown)}.",
        "",
    ]
    if state["why"]:
        lines += [f"Stale: {STALE[state['why']]}.", ""]
    here = [f for f in shown["findings"] if f["card"] == name and f["id"] not in shown["gone"]]
    settled = shown["settled"]
    for title, kind in (("Corrections", "correction"), ("Wording", "wording")):
        still = [f for f in here if f["kind"] == kind and f["id"] not in settled]
        lines += _list(title, [_finding(f, None) for f in still])
    done = [_finding(f, settled[f["id"]]) for f in here if f["id"] in settled]
    return lines + _list("Settled", done)


def render_markdown(report: ReaderReport, shown: Mapping, filed: datetime) -> str:
    lines = review.header(report["draft"], "reader", report["command"])
    lines += [
        "A model read this draft as each reader below. A finding is its judgement: check a",
        "correction before you use it.",
        "",
        f"Filed {filed:%Y-%m-%d %H:%M} UTC. An answer given since, a dismissal or a known word,",
        "shows in the webapp and in `review reader`, not here.",
        "",
    ]
    for state in shown["states"]:
        lines += _card(state, shown)
    if shown["glossary"]:
        lines += ["## Glossary lines earlier chapters lack", ""]
        lines += [
            f"- **{inert(line['term'])}**, for {inert(line['title'])}: {inert(line['definition'])}"
            for line in shown["glossary"]
        ]
    return "\n".join(lines).rstrip() + "\n"


def _known(word: KnownWord) -> str:
    where = word["title"] or "this draft"
    where += ", in another sense" if word["sense"] else ""
    said = "".join(f"\n  > {sentence}" for sentence in word["sentences"])
    return f"- {word['term']} ({where}){said}"


def brief(reader: str, earlier: Taught, known: Known, alone: bool, mark: str) -> str:
    lines = [reader.rstrip(), "", "# Taught in earlier chapters", ""]
    lines += [f"- {row['term']} ({row['title']}): {row['definition']}" for row in earlier["terms"]]
    if alone:
        lines.append("Nothing: this draft is read as if it stood by itself.")
    elif not earlier["terms"]:
        lines.append("Nothing.")
    if earlier["no_glossary"]:
        lines += ["", f"No glossary to take terms from: {', '.join(earlier['no_glossary'])}."]
    if earlier["drafts"]:
        lines += ["", "The earlier chapters:", *(f"- {path}" for path in earlier["drafts"])]
    lines += ["", f"# Known in this {'book' if earlier['book'] else 'draft'}", ""]
    lines += [_known(word) for word in known.words] or ["Nothing."]
    lines += [f"\n{note}" for note in dict.fromkeys([*earlier["notes"], *known.notes])]
    return "\n".join([*lines, "", f"Text as read: {mark}"]) + "\n"
