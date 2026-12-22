"""What `review verbatim`'s four modes print, each from its payload alone."""

import shlex

from chitragupta.cli.review import _emit
from chitragupta.core.review.passage_diff import one_line
from chitragupta.core.review.verbatim_check import (
    VerbatimLocatePayload,
    VerbatimOverlapPayload,
    VerbatimRecheckPayload,
    VerbatimScanPayload,
    VerbatimScanShown,
)
from chitragupta.core.review.verbatim_check._scan_notes import (
    _draft_position,
    _flags,
    _not_run_lines,
    _page_range,
    _tier_note,
    _words_note,
)


def render_overlap(payload: VerbatimOverlapPayload) -> str:
    citekey = payload["citekey"]
    if not payload["source_found"]:
        return f"no source text for {citekey}\n"
    lines = (
        [] if payload["runs"] else [f"{citekey}: no verbatim run of >= {payload['n']} words found"]
    )
    lines += [
        f"  [{run['words']} words, pdf p.{run['page']}] {run['fragment']}\n"
        f"      in: {run['context']}..."
        for run in payload["runs"]
    ]
    return "".join(f"{line}\n" for line in lines)


def render_locate(payload: VerbatimLocatePayload) -> str:
    lines = [f"{payload['citekey']}: {payload['pages']} pdf pages"]
    for found in payload["phrases"]:
        top = ", ".join(f"p.{hit['page']} ({hit['score']:.0%})" for hit in found["best"])
        lines.append(f"  {found['phrase']!r}\n      -> {top}")
    return "".join(f"{line}\n" for line in lines)


def _finding_lines(finding: dict) -> list[str]:
    flags = _flags(finding)
    flag_text = f" [{', '.join(flags)}]" if flags else ""
    position = _draft_position(finding)
    where = f", draft {position}" if position else ""
    lines = [
        f"  [{_words_note(finding)}, pdf {_page_range(finding)}{where}] "
        f"{finding['citekey']} ({_tier_note(finding)}){flag_text}"
    ]
    # "draft:" only where a source side is printed beside it.
    if finding["source_text"] is None:
        lines.append(f"      {finding['fragment']}")
    else:
        lines.append(f"      draft:  {finding['fragment']}")
        lines.append(f"      source: {finding['source_text']}")
    lines.append(f"      in: {finding['context']}...")
    return lines


def _marked_text(marked: list) -> str:
    return "".join(piece["text"] for piece in marked)


def _command(verb: str, draft: str, *flags: str) -> str:
    return shlex.join(["python", "-m", "chitragupta.review", *verb.split(), draft, *flags])


def _where(card: dict) -> str:
    last = f"-{card['end_page']}" if card["end_page"] != card["page"] else ""
    cites = "does not cite it"
    if card["cites_shown"]:
        cites = "cites it"
    elif card["cites_source"]:
        cites = "cites another paper the passage matches"
    return f"{card['citekey']} p.{card['page']}{last} (the paragraph {cites})"


def _source_line(card: dict) -> str:
    if card["kind"] == "copied":
        return "  source: the same words"
    if card["source"] is not None:
        return f"  source: {_marked_text(card['source'])}"
    if card["kind"] == "near copy":
        return f"  source: {card['matched_words']} words match the source, in order"
    return "  source: its words are not known"


def _quote_line(card: dict) -> list[str]:
    """What the webapp's card says of Quote it, which has nothing to say of
    some copies it cannot offer it on."""
    if card["kind"] != "copied" or card["state"] == "accepted":
        return []
    if card["quote"]:
        return [f"  quote it: {one_line(card['quote']['text'])}"]
    if card["quoted"]:
        return ["  quote it: already in quotation marks"]
    return [] if card["cites_shown"] else ["  quote it: add the citation first"]


def _commands(card: dict, draft: str) -> list[str]:
    if card["state"] == "accepted":
        undo = [word for each in card["accepted_ids"] for word in ("--unaccept", each)]
        return [
            "  accepted: the agenda no longer flags it until its words change",
            f"  unaccept: {_command('agenda', draft, *undo)}",
        ]
    lines = []
    if card["needs_refile"]:
        lines.append(f"  first: {_command('verbatim scan', draft, '--write', '--lexical')}")
    accept = [word for each in card["agenda_ids"] for word in ("--accept", each)]
    return [*lines, f"  accept: {_command('agenda', draft, *accept)}"]


def card_lines(card: dict, draft: str) -> list[str]:
    """How `review verbatim-cards` and `review verbatim scan --line` print one card."""
    lines = [
        f"line {card['line']} [{card['state']}] {card['kind']}: {_where(card)}",
        f"  draft:  {_marked_text(card['draft'])}",
        _source_line(card),
        *_quote_line(card),
    ]
    lines += [f"  also: {each['citekey']} p.{each['page']}" for each in card["also"]]
    return lines + _commands(card, draft)


def render_cards(cards: list, draft: str, line: int, note: str | None = None) -> str:
    """From the payload alone, so `--json` rendered is the text printed."""
    if note:
        return f"{note}\n"
    if not cards:
        return f"No verbatim finding on line {line}.\n"
    return "\n".join("\n".join(card_lines(card, draft)) for card in cards) + "\n"


def render_scan_report(report: VerbatimScanShown) -> str:
    findings = report["findings"]
    if not findings:
        text = f"no verbatim run of >= {report['min_run']} words found anywhere in the draft"
    else:
        text = "\n".join(line for finding in findings for line in _finding_lines(finding))
    if report["suppressed"]:
        text += (
            f"\n\n{report['suppressed']} finding(s) suppressed by the allowlist "
            f"({report['allowlist']})."
        )
    for line in _not_run_lines(report["tiers_not_run"]):
        text += f"\n\n{line}"
    text += "\n"
    if "cards" in report:
        cards, draft, line = report["cards"], report["draft"], report["line"]
        text += "\n" + render_cards(cards, draft, line, report.get("note"))
    return text


def render_scan(payload: VerbatimScanPayload) -> str:
    return render_scan_report(payload) + _emit.written_lines(payload["written"])


def render_recheck(payload: VerbatimRecheckPayload) -> str:
    lines = [
        f"baseline: {payload['baseline']}",
        f"floor:    --min-run {payload['min_run']} --gap {payload['gap']} (from the baseline)",
        "",
    ]
    for label in ("resolved", "persisting", "new"):
        items = payload[label]
        lines.append(f"  {label} ({len(items)}):")
        if not items:
            lines.append("      -")
        for f in items:
            lines.append(
                f"      {f['id']}  [{f['span_words']} words, {f['severity']}] "
                f"{f['citekey']} {_page_range(f)}"
                + (f" -- draft {_draft_position(f)}" if _draft_position(f) else "")
            )
        lines.append("")
    before, after = payload["objective_before"], payload["objective_after"]
    lines.append(f"objective findings (long + short): {before} -> {after} ({after - before:+d})")
    for warning in payload["warnings"]:
        lines.append(f"\nwarning: {warning}")
    return "\n".join(lines) + "\n"
