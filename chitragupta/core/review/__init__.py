"""The review layer's shared spine: where a report goes, and what it looks like.

Eleven review aids (citation_provenance, citation_coverage, verbatim_check,
synthesis, figure_layout, uncited_prose, quotation, agenda, claim_support,
citekey_union, verbatim_digest) each read a draft and produce evidence for
a human judgement. None gates, blocks or takes the write lock, and all are
interpreter tier 1. docs/ARCHITECTURE.md's "Layer 4: the review layer" is
the definition; this module gives the eleven one output contract.

Reports mirror the draft's path, `content/drafts/<topic>/survey.md` ->
`content/review/<topic>/survey.<aid>.md`, with `.tex`/`.pdf` beside the
`.md` rather than in `content/rendered/`, the drafting layer's publish
output. A `.json` sibling serialises the same findings, never a second
computation, so callers need not regex the Markdown (#127).

No timestamp in a report, so two runs over an unchanged draft diff
byte-identical. Every report opens with a not-a-verdict banner, because a
file found on disk months later is the case the docs cannot reach.
"""

import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import _private_use
from chitragupta.core import events, results
from chitragupta.core.envelope import Envelope, version
from chitragupta.core.review._paths import report_dir, require_reviewable, reviewable

# Value is the suffix between the draft's stem and the extension
# (survey.provenance.md); one table, so no report kind is invented by typo.
AIDS = {
    "provenance": "Citation provenance",
    "verbatim": "Verbatim scan",
    "coverage": "Citation coverage",
    "synthesis": "Multi-source synthesis",
    "figure": "TikZ layout check",
    "uncited": "Uncited prose",
    "quotation": "Quotation integrity",
    "agenda": "Agenda",
    "support": "Claim support",
    "union": "Citekey union",
    "digest": "Verbatim digest",
    "authorship": "Authorship",
}

# Names its sources rather than linking them: report depth under
# content/review/ varies, so a relative link would break.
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


class ReportReady(TypedDict):
    kind: Literal["review_report"]
    report: Mapping[str, object]


def report_path(draft: Path, aid: str, suffix: str = "md") -> Path:
    """`content/review/<topic>/<stem>.<aid>.<suffix>` for `draft`."""
    if aid not in AIDS:
        raise ValueError(f"Unknown review aid {aid!r}; expected one of {sorted(AIDS)}.")
    return report_dir(draft) / f"{Path(draft).stem}.{aid}.{suffix}"


def filed_formats(draft: Path, aid: str) -> list[str]:
    """`md`, and each render of `aid`'s report already beside it: what
    filing it again must replace, so no older render is left behind."""
    renders = [fmt for fmt in FORMATS[1:] if report_path(draft, aid, fmt).exists()]
    return ["md", *renders]


def header(draft: Path, aid: str, command: str) -> list[str]:
    """The Markdown lines every report opens with: title, banner, draft,
    command, version. Deliberately no date (see the module docstring).
    """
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
    """`BANNER` without its Markdown, derived so the two cannot drift."""
    return BANNER.removeprefix("> ").replace("**", "")


def envelope(draft: Path, aid: str, command: str) -> dict[str, str]:
    """The provenance fields every aid's JSON payload opens with, the data
    counterpart of `header()`. The notice leads and there is no date, for
    the module docstring's reasons. Returns a fresh dict for the caller's
    findings.
    """
    return {
        "notice": notice(),
        "aid": aid,
        "draft": str(draft),
        "command": command,
        "version": version(),
    }


def placed(env: Envelope, report: Mapping[str, object]) -> dict:
    """`report` with `env`'s `verb` after `aid`; refuses a report that
    records another command or version than `env`."""
    if (report["command"], report["version"]) != (env["command"], env["version"]):
        raise ValueError(f"{report['aid']}'s report and its envelope disagree.")
    return {"notice": report["notice"], "aid": report["aid"], "verb": env["verb"], **report}


def write_json(draft: Path, aid: str, payload: dict) -> Path:
    """Writes `payload` as `<stem>.<aid>.json` beside the Markdown report.

    Not one of `write()`'s formats: those are renders through
    `render_output`, and this is the findings themselves. `indent=2` and a
    trailing newline because it is also diffed and committed by a person.
    """
    path = report_path(draft, aid, "json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return path


def _note(text: str) -> None:
    events.emit(events.Notice(kind="notice", channel="note", text=text))


def write(draft: Path, aid: str, body: str, formats: list[str]) -> dict[str, Path]:
    """Writes `body` as `<stem>.<aid>.md` and renders the other `formats`
    beside it. Returns `{format: path}` for what succeeded.

    A missing pandoc/LuaLaTeX, or any other failure in
    `render_output._failures.RENDER_FAILURES`, skips that format rather
    than failing the run.
    """
    md_path = report_path(draft, aid)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    # Before the .md, so the .tex/.pdf can set every character (#1125); the
    # .json, written separately, keeps the original.
    body, markers = _private_use.mark(body)
    if markers:
        _note(_private_use.note(markers))
    md_path.write_text(body, encoding="utf-8")
    written = {"md": md_path}

    # `json` is dropped, not passed to `render_output`: pandoc accepts `json`
    # as its own AST format and would overwrite the payload `write_json` files.
    remaining = [fmt for fmt in formats if fmt not in ("md", "json")]
    if not remaining:
        return written

    # Lazy, only to keep the import cost off the md-only path.
    import subprocess

    from chitragupta.core.draft import render_output
    from chitragupta.core.draft.render_output._failures import RENDER_FAILURES

    for fmt in remaining:
        try:
            written[fmt] = render_output.render(str(md_path), fmt, output_dir=md_path.parent)
        except subprocess.CalledProcessError as exc:
            # Source characters (e.g. circled digits) no font can set: a
            # real render failure, not a bug in this report.
            _note(
                f"  WARNING: skipped {fmt} -- pandoc failed: {exc.stderr or exc}"
                + _drop_earlier(draft, aid, fmt)
            )
        except RENDER_FAILURES as exc:
            # Every other render() refusal (missing binary, output dir
            # outside content/, render gate refusing an unknown `[@key]`,
            # #949): skip one format, since the .md and the agenda's .json
            # are already filed. The shared tuple catches future failures.
            _note(f"  WARNING: skipped {fmt} -- {exc}" + _drop_earlier(draft, aid, fmt))
    return written


def _drop_earlier(draft: Path, aid: str, fmt: str) -> str:
    """An earlier run's render beside this run's `.md` would read as
    current (#1405), so a skipped format leaves no file at all."""
    earlier = report_path(draft, aid, fmt)
    if not earlier.exists():
        return ""
    earlier.unlink()
    return f"; removed the earlier {fmt}"


def file_report(
    draft: Path,
    aid: str,
    report: Mapping[str, object],
    markdown: str,
    formats: Sequence[str],
    notes: list[str],
) -> dict[str, str]:
    """Files `markdown` (and its renders) and `report` as `.json`, ending
    with the notes so far; returns `{format: path}` for what was written."""
    written = write(draft, aid, markdown, list(formats))
    written["json"] = write_json(draft, aid, results.noted(report, notes))
    return {fmt: str(path) for fmt, path in written.items()}


def show(report: Mapping[str, object]) -> None:
    """Hands `report` to `cli/` at the point the command prints it."""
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
    """Shows `report` before filing it, since the report prints ahead of
    any note the filing writes; files it only when `filing`."""
    show(report)
    if not filing:
        return {}
    return file_report(draft, aid, report, markdown(), formats, notes)


def read_baseline(path: str | Path, aid: str, label: str) -> dict:
    """A filed `<stem>.<aid>.json`, read back as a `--baseline` basis.

    Refuses unreadable JSON and another aid's payload (also a dict, which
    would report every item as new). `label` is the refusal's noun phrase
    ("an agenda payload").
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
