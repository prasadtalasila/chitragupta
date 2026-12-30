"""The short per-finding notes both report forms print, shared so the two forms cannot disagree."""


def finding_flags(finding: dict) -> list[str]:
    flags = []
    if not finding["cites_source"]:
        flags.append("UNCITED SOURCE")
    if finding["quoted"]:
        flags.append("quoted")
    return flags


def _matched_note(finding: dict) -> str:
    if finding["matched_words"] == finding["span_words"]:
        return ""
    return f", {finding['matched_words']} matched"


def words_note(finding: dict) -> str:
    """On the embedding tier `matched_words` is the aligned sentences' width, not shared wording, so
    it says `aligned`.
    """
    if finding["tier"] != "embedding":
        return f"{finding['span_words']} words{_matched_note(finding)}"
    if finding["matched_words"] == finding["span_words"]:
        return f"{finding['span_words']} words aligned"
    return (
        f"{finding['span_words']} words aligned, {finding['matched_words']} in matched sentence(s)"
    )


def tier_note(finding: dict) -> str:
    """The score sits in the tier's parenthesis: shifted-cosine units, comparable to nothing
    else.
    """
    if finding["score"] is None:
        return f"tier={finding['tier']}"
    return f"tier={finding['tier']}, score={finding['score']}"


def page_range(finding: dict) -> str:
    """A remainder shorter than the n-gram size can reach a page without moving `end_page`."""
    page, end_page = finding["page"], finding["end_page"]
    return f"p.{page}" if page == end_page else f"p.{page}-{end_page}"


def draft_position(finding: dict) -> str:
    """Degrades key by key, since `recheck` reads older baselines. Not shared with
    `review/agenda/_render.py`, which imports no aid module; tests keep the two in step.
    """
    parts = []
    if finding.get("line") is not None:
        parts.append(f"line {finding['line']}")
    para, end_para = finding.get("paragraph"), finding.get("end_paragraph")
    if para is not None:
        parts.append(f"paragraph {para}" if para == end_para else f"paragraphs {para}-{end_para}")
    return ", ".join(parts)


def not_run_lines(not_run: list[dict]) -> list[str]:
    """ "did not run" only for `partial: False` (#499)."""
    return [_not_run_line(entry) for entry in not_run]


def _not_run_line(entry: dict) -> str:
    if entry.get("earlier"):
        changed = entry.get("changed")
        left_out = "; restatements left out, their words changed since that run: "
        capped = entry.get("capped")
        cut = f"; that run was capped at --limit {capped}, so it may have cut others"
        return (
            f"tier {entry['tier']} did not run on this text: {entry['reason']}"
            + (f"{left_out}{changed}" if changed else "")
            + (cut if capped else "")
        )
    if not entry.get("partial"):
        return f"tier {entry['tier']} did not run: {entry['reason']}"
    return f"tier {entry['tier']} ran, but not against everything: {entry['reason']}"
