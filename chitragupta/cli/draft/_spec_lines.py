"""`draft spec`'s text: each mode's lines, from its payload alone."""

from collections.abc import Iterator, Mapping
from typing import Any

from chitragupta.core.progname import prog_for
from chitragupta.cli.draft._dossier_lines import Line, out, stdout_of
from chitragupta.core.draft.spec._align import SpecAlignPayload
from chitragupta.core.draft.spec._commands import (
    SpecInitPayload,
    SpecShowPayload,
    SpecSignPayload,
)
from chitragupta.core.draft.spec._edit import SpecWritePayload
from chitragupta.core.draft.spec._seed import SpecSeedPayload
from chitragupta.core.draft.spec._status_types import (
    SpecBooksPayload,
    SpecPipelinePayload,
    SpecStatusPayload,
)


def _plural(count: int, word: str) -> str:
    return f"{count} {word}" if count == 1 else f"{count} {word}s"


def breakdown(counts: Mapping[str, int]) -> str:
    """Not "N unit(s)": `unit status` counts only draftable units, so one word read as two
    counts.
    """
    return ", ".join(_plural(count, kind) for kind, count in counts.items())


def wrote_spec(written: Mapping[str, Any]) -> Iterator[Line]:
    yield out(
        f"Wrote {written['path']}. Edit it, then approve it with "
        f"`{prog_for('draft')} spec sign {written['book']}`.\n"
    )


def scaffolded_lines(payload: SpecInitPayload) -> Iterator[Line]:
    for line in payload["scaffolded"]:
        yield out(f"{line}\n")


def render_init(payload: SpecInitPayload) -> str:
    return stdout_of([*wrote_spec(payload), *scaffolded_lines(payload)])


def _text_lines(payload: SpecShowPayload) -> Iterator[Line]:
    yield out(payload["text"] or "")
    if payload["problems"]:
        yield out("\nProblems:\n")
        for problem in payload["problems"]:
            yield out(f"[spec] {problem}\n")
    if payload["diff"]:
        yield out("\nChanged since it was signed:\n")
        for line in payload["diff"]:
            yield out(f"{line}\n")


def show_lines(payload: SpecShowPayload) -> Iterator[Line]:
    if payload["text"] is not None:
        yield from _text_lines(payload)
        return
    unit = payload["unit"]
    if unit is None:
        yield out(f"{payload['title']}\n")
        if payload["author"]:
            yield out(f"  author: {payload['author']}\n")
        yield out(f"  solutions: {payload['solutions']}\n")
        for entry in payload["units"]:
            yield out(f"{'  ' * entry['depth']}[{entry['id']}] {entry['title']}\n")
        return
    yield out(f"# {unit['title']}\n")
    yield out(f"- id: {unit['id']}\n")
    yield out(f"- kind: {unit['kind']}\n")
    yield out(f"- in: {' > '.join(unit['ancestor_titles']) or payload['title']}\n")
    yield out(f"- signed off: {'yes' if payload['signed_off'] else 'no'}\n")
    yield out("\n")
    yield out(f"{unit['brief']}\n")


def render_show(payload: SpecShowPayload) -> str:
    return stdout_of(show_lines(payload))


def signed_lines(signed: Mapping[str, Any]) -> Iterator[Line]:
    yield out(f"Signed off {breakdown(signed['breakdown'])} at digest {signed['digest']}.\n")
    yield out(f"Wrote {signed['path']}.\n")


def stamped_lines(payload: SpecSignPayload) -> Iterator[Line]:
    if payload["stamped"]:
        yield out(f"{payload['stamped']}\n")


def render_sign(payload: SpecSignPayload) -> str:
    return stdout_of([*signed_lines(payload), *stamped_lines(payload)])


def status_lines(payload: SpecStatusPayload) -> Iterator[Line]:
    yield out(f"{payload['spec']}: {payload['title']}\n")
    yield out(f"  {breakdown(payload['breakdown'])}\n")
    recorded, current = payload["recorded"], payload["digest"]
    if recorded is None:
        yield out("  not signed off: nobody has approved this outline yet.\n")
    elif recorded != current:
        yield out(f"  changed since sign-off: approved at {recorded}, now {current}.\n")
        yield from _moved_lines(payload)
    else:
        yield out(f"  signed off at digest {recorded}.\n")


def _moved_lines(payload: SpecStatusPayload) -> Iterator[Line]:
    chapters = payload["chapters"]
    if chapters is None:
        return
    if chapters["moved"]:
        yield out(f"  chapters changed: {', '.join(chapters['moved'])}\n")
    if chapters["gone"]:
        yield out(f"  chapters no longer in the outline: {', '.join(chapters['gone'])}\n")
    if chapters["part_changed"]:
        yield out(f"  chapters whose part changed: {', '.join(chapters['part_changed'])}\n")
    if not chapters["moved"] and not chapters["gone"] and not chapters["part_changed"]:
        yield out("  no chapter changed: the edit is outside every chapter's span.\n")


_STOP_MARKS = {"done": "[x]", "assembled": "[x]", "unrecorded": "[~]", "problems": "[!]"}


def pipeline_lines(payload: SpecPipelinePayload) -> Iterator[Line]:
    yield out(f"{payload['book']}: {payload['title'] or 'an outline that does not parse'}\n")
    for stop in payload["stops"]:
        mark = "[>]" if stop["id"] == payload["current"] else _STOP_MARKS.get(stop["state"], "[ ]")
        detail = f" -- {stop['detail']}" if stop["detail"] else ""
        yield out(f"{mark} {stop['label']}, {stop['state']}{detail}\n")
        if stop["next"]:
            yield out(f"    Next: {stop['next']['said']}\n")
            for reason in stop["next"]["reasons"]:
                yield out(f"        {reason}\n")


def books_lines(payload: SpecBooksPayload) -> Iterator[Line]:
    if not payload["books"]:
        yield out("No book has a spec yet.\n")
    for book in payload["books"]:
        yield out(f"{book['book']}: {book['title'] or 'does not parse'} ({book['state']})\n")


def status_view_lines(
    payload: SpecStatusPayload | SpecPipelinePayload | SpecBooksPayload,
) -> Iterator[Line]:
    view = payload.get("view")
    if view == "pipeline":
        return pipeline_lines(payload)
    if view == "books":
        return books_lines(payload)
    return status_lines(payload)


def render_status_view(payload: SpecStatusPayload | SpecPipelinePayload | SpecBooksPayload) -> str:
    return stdout_of(status_view_lines(payload))


def _chapter_lines(report: Mapping[str, Any]) -> Iterator[Line]:
    yield out(f"  {report['id']:<24} {report['title']}\n")
    if not report["section_described"]:
        yield out("    described at chapter level; nothing to align.\n")
        return
    if not report.get("written"):
        yield out(f"    not written yet: {report['draft']}\n")
        return
    for title in report["not_authored"]:
        yield out(f"    not authored: {title}\n")
    for title in report["not_declared"]:
        yield out(f"    not declared: {title}\n")
    for declared, authored in report["renamed"]:
        yield out(f"    renamed: {declared} -> {authored}\n")
    if report["out_of_order"]:
        yield out("    out of order: the sections are all here, in a different sequence.\n")
    if not report["findings"]:
        yield out("    aligned.\n")


def align_lines(payload: SpecAlignPayload) -> Iterator[Line]:
    yield out(f"{payload['spec']}: {payload['title']}\n")
    for chapter in payload["chapters"]:
        yield from _chapter_lines(chapter)


def render_align(payload: SpecAlignPayload) -> str:
    return stdout_of(align_lines(payload))


def seed_lines(payload: SpecSeedPayload) -> Iterator[Line]:
    verb = "would add" if payload["dry_run"] else "added"
    for report in payload["chapters"]:
        yield out(f"  {report['id']:<24} {report['title']}\n")
        if not report["added"]:
            yield out("    unchanged: every declared section is already named.\n")
            continue
        for title in report["added"]:
            yield out(f"    {verb}: {title}\n")


def render_seed(payload: SpecSeedPayload) -> str:
    return stdout_of(seed_lines(payload))


def written_lines(payload: SpecWritePayload) -> Iterator[Line]:
    yield out(f"Wrote {payload['path']}: {payload['state']}, digest {payload['digest']}.\n")
    if payload["state"] != "signed":
        yield out("It is not signed off: approve it with `spec sign`.\n")


def render_write(payload: SpecWritePayload) -> str:
    return stdout_of(written_lines(payload))
