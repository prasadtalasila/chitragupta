"""The review layer's shared spine: where a report goes, and what it looks like
(docs/ARCHITECTURE.md, "Layer 4: the review layer"). No aid gates, blocks or takes the write lock.

The `.json` sibling serialises the same findings as the Markdown, never a second computation. No
timestamp in a report, so two runs over an unchanged draft diff byte-identical. Every report opens
with a not-a-verdict banner.
"""

import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Literal, NotRequired, TypedDict

from chitragupta.core import _private_use
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core import events, report_staging, results
from chitragupta.core.envelope import Envelope, version
from chitragupta.core.refusals import Conflict
from chitragupta.core.report_kinds import AIDS, filed_for, recorded_name
from chitragupta.core.review._paths import report_dir, report_name, require_reviewable, reviewable

# Names its sources rather than linking them: report depth under content/review/ varies, so a
# relative link would break.
BANNER = (
    "> **Review aid, not a gate.** This report is evidence for a human "
    "judgement, never a verdict. A driver may read it back; no draft is "
    "blocked by what it says. See SOUL.md, and "
    'docs/ARCHITECTURE.md\'s "Layer 4: the review layer".'
)

FORMATS = ("md", "tex", "pdf")

REPORT_READY = "review_report"


class AidEnvelope(Envelope):
    notice: str
    aid: str
    draft: str
    # Of the draft the run read; absent from a reader report and from one filed before 9.65.
    draft_digest: NotRequired[str]


class ReportReady(TypedDict):
    kind: Literal["review_report"]
    report: Mapping[str, object]


def report_path(draft: Path, aid: str, suffix: str = "md") -> Path:
    if aid not in AIDS:
        raise ValueError(f"Unknown review aid {aid!r}; expected one of {sorted(AIDS)}.")
    return report_dir(draft) / report_name(draft, aid, suffix)


def filed_formats(draft: Path, aid: str) -> list[str]:
    """What filing a report again renders: only what is still current with its `.md`."""
    md = report_path(draft, aid)
    renders = [
        fmt
        for fmt in FORMATS[1:]
        if md.is_file()
        and (render := report_path(draft, aid, fmt)).is_file()
        and render.stat().st_mtime_ns >= md.stat().st_mtime_ns
    ]
    return ["md", *renders]


def header(draft: Path, aid: str, command: str) -> list[str]:
    """Deliberately no date (see the module docstring)."""
    return [
        f"# {AIDS[aid]}: {draft}",
        "",
        BANNER,
        "",
        f"- Draft: `{draft}`",
        f"- Command: `{command}`",
        f"- chitragupta {version()}",
        "",
    ]


def notice() -> str:
    """Derived from `BANNER` so the two cannot drift."""
    return BANNER.removeprefix("> ").replace("**", "")


def envelope(draft: Path, aid: str, command: str) -> dict[str, str]:
    """Deliberately no date (see the module docstring). Returns a fresh dict for the caller's
    findings.
    """
    digest = report_staging.digest_of(draft)
    return {
        "notice": notice(),
        "aid": aid,
        "draft": str(draft),
        "command": command,
        "version": version(),
        **({"draft_digest": digest} if digest else {}),
    }


def placed(env: Envelope, report: Mapping[str, object]) -> dict:
    """Refuses a report that records another command or version than `env`."""
    if (report["command"], report["version"]) != (env["command"], env["version"]):
        raise ValueError(f"{report['aid']}'s report and its envelope disagree.")
    return {"notice": report["notice"], "aid": report["aid"], "verb": env["verb"], **report}


def write_json(draft: Path, aid: str, payload: dict) -> Path:
    """Not one of `write()`'s formats: those are renders through `render_output`, and this is the
    findings themselves.
    """
    path = report_path(draft, aid, "json")
    require_own_report(draft, aid)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Whole or not at all: a torn sidecar would be read back by `agenda` and every later recheck.
    write_atomically(report_staging.staged(path), json.dumps(payload, indent=2) + "\n")
    return path


def filed_elsewhere(draft: Path, path: Path) -> str | None:
    """The name of the other file of the stem whose report `path` holds; None when it is this
    draft's, names no draft, or cannot be read.
    """
    try:
        filed = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(filed, dict) or filed_for(draft, filed):
        return None
    return recorded_name(filed)


def require_own_report(draft: Path, aid: str) -> None:
    path = report_path(draft, aid, "json")
    other = filed_elsewhere(draft, path)
    if other is not None:
        raise Conflict(
            f"{path} is the {aid} report of {other}, and filing {Path(draft).name}'s would replace "
            "it: report files are named by the draft's stem alone. Nothing was written. Rename "
            "one of the two drafts, or move that report away first."
        )


def series(version: object) -> str | None:
    """`major.minor`: a patch release cannot change what the pipeline does. `None` for a missing or
    non-string version and for `"unknown"`, which is no reason to refuse a comparison.
    """
    if not isinstance(version, str) or version == "unknown":
        return None
    return ".".join(version.split(".")[:2])


def require_baseline_for(draft: Path, payload: Mapping[str, object], path: str | Path) -> None:
    """Another draft's baseline would report every one of its findings as repaired."""
    if not filed_for(draft, payload):
        raise ValueError(
            f"{path} is a baseline of {recorded_name(payload)}, not of {Path(draft).name}: "
            "compare a draft only against a baseline filed for that draft."
        )


def _note(text: str) -> None:
    events.emit(events.Notice(kind="notice", channel="note", text=text))


def write(draft: Path, aid: str, body: str, formats: list[str]) -> dict[str, Path]:
    """Returns `{format: path}` for what succeeded: any failure in
    `render_output._failures.RENDER_FAILURES` skips that format rather than failing the run.
    """
    md_path = report_path(draft, aid)
    require_own_report(draft, aid)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    # Before the .md, so the .tex/.pdf can set every character (#1125); the .json, written
    # separately, keeps the original.
    body, markers = _private_use.mark(body)
    if markers:
        _note(_private_use.note(markers))
    staged = report_staging.staged(md_path)
    write_atomically(staged, body)
    written = {"md": md_path}

    # `json` is dropped, not passed to `render_output`: pandoc accepts `json` as its own AST format
    # and would overwrite the payload `write_json` files.
    remaining = [fmt for fmt in formats if fmt not in ("md", "json")]
    if not remaining:
        return written

    # Lazy, only to keep the import cost off the md-only path.
    import subprocess

    from chitragupta.core.draft import render_output
    from chitragupta.core.draft.render_output._failures import RENDER_FAILURES

    for fmt in remaining:
        try:
            request = render_output.RenderRequest(str(staged), fmt, output_dir=staged.parent)
            written[fmt] = md_path.parent / render_output.render(request).name
        except subprocess.CalledProcessError as exc:
            # Source characters no font can set: a real render failure, not a bug in this report.
            _note(f"  WARNING: skipped {fmt} -- pandoc failed: {exc.stderr or exc}")
        except RENDER_FAILURES as exc:
            # Skip one format, since the .md and the agenda's .json are already filed.
            _note(f"  WARNING: skipped {fmt} -- {exc}")
    return written


def file_report(
    draft: Path,
    aid: str,
    report: Mapping[str, object],
    markdown: str,
    formats: Sequence[str],
    notes: list[str],
) -> dict[str, str]:
    written = write(draft, aid, markdown, list(formats))
    written["json"] = write_json(draft, aid, results.noted(report, notes))
    return {fmt: str(path) for fmt, path in written.items()}


def show(report: Mapping[str, object]) -> None:
    events.emit(ReportReady(kind=REPORT_READY, report=report))


def show_then_file(
    draft: Path,
    aid: str,
    report: Mapping[str, object],
    markdown: Callable[[], str],
    formats: Sequence[str],
    *,
    filing: bool,
    notes: list[str],
) -> dict[str, str]:
    """The report shows before any note the filing writes."""
    show(report)
    if not filing:
        return {}
    return file_report(draft, aid, report, markdown(), formats, notes)


def read_baseline(path: str | Path, aid: str, label: str) -> dict:
    """Refuses unreadable JSON and another aid's payload, which is also a dict and would report
    every item as new.
    """
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"Cannot read the baseline {path}: {exc}") from None
    except json.JSONDecodeError:
        raise ValueError(
            f"{path} is not {label} -- it is not valid JSON. "
            f"Write one with `review {aid} <draft>`, which files it as "
            "the report's .json sibling."
        ) from None
    if not isinstance(payload, dict) or payload.get("aid") != aid or "items" not in payload:
        raise ValueError(
            f"{path} is not {label}. Write one with `review {aid} <draft>`, "
            "which files it as the report's .json sibling."
        )
    return payload
