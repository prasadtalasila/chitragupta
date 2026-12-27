"""`draft tokens show`: what the logged sessions spent, by draft, skill, harness or session."""

from pathlib import Path
from typing import TypedDict

from chitragupta.core import config, results
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.tokens import _log
from chitragupta.core.tokens._attribute import Chunk, read
from chitragupta.core.tokens._run_mark import under_drafts
from chitragupta.core.tokens._walk import attribute

GROUPINGS = ("draft", "skill", "harness", "session")
NO_SKILL = "(none)"
NO_EFFORT = "not recorded"
SUBAGENTS_UNKNOWN = (
    "marked from a Codex session whose subagent threads were not counted: "
    "what they spent may be missing."
)
INCLUDES_EARLIER = (
    "includes what the same session did before the run started: no start line bounds it."
)

SHOW = Invocation(
    "draft tokens show",
    Option("draft", "--draft"),
    Option("by", "--by", default="draft"),
)


class TokensRow(TypedDict):
    key: str
    sessions: int
    harnesses: int
    input: int
    output: int
    total: int
    lower_bound: bool
    irregular: bool
    includes_earlier: bool
    subagents_unknown: bool
    harness: str | None
    model: str | None
    effort: str | None
    skills: list[str]
    ended: str | None
    cost_usd: float | None


class ShowPayload(Envelope, results.Noted):
    by: str
    rows: list[TokensRow]
    unattributed: TokensRow | None
    summary: TokensRow
    lines: int
    skipped_lines: int
    log: str
    drafts_dir: str


def _key(chunk: Chunk, by: str) -> str:
    if by == "draft":
        return chunk.draft or ""
    return {"skill": chunk.skill or NO_SKILL, "harness": chunk.harness, "session": chunk.session}[
        by
    ]


def _row(key: str, chunks: list[Chunk], by: str) -> TokensRow:
    spent_in, spent_out = sum(c.input for c in chunks), sum(c.output for c in chunks)
    costs = [c.cost for c in chunks if c.cost is not None]
    single = by == "session"
    return TokensRow(
        key=key,
        sessions=len({(c.harness, c.session) for c in chunks}),
        harnesses=len({c.harness for c in chunks}),
        input=spent_in,
        output=spent_out,
        total=spent_in + spent_out,
        lower_bound=any(c.lower_bound for c in chunks),
        irregular=any(c.irregular for c in chunks),
        includes_earlier=any(c.includes_earlier for c in chunks),
        subagents_unknown=any(c.draft is not None and not c.subagents for c in chunks),
        harness=chunks[0].harness if single else None,
        model=chunks[-1].model if single else None,
        effort=chunks[-1].effort if single else None,
        skills=sorted({c.skill for c in chunks if c.skill}),
        ended=max(c.ended for c in chunks) if single else None,
        cost_usd=sum(costs) if costs else None,
    )


def _ordered(rows: list[TokensRow], by: str) -> list[TokensRow]:
    rows = sorted(rows, key=lambda row: row["key"])
    if by == "session":
        return sorted(rows, key=lambda row: row["ended"] or "", reverse=True)
    return sorted(rows, key=lambda row: -row["total"])


def _only(chunks: list[Chunk], draft: str) -> list[Chunk]:
    keys = {chunk.draft for chunk in chunks}
    wanted = draft if draft in keys else under_drafts(Path(draft))
    return [chunk for chunk in chunks if chunk.draft == wanted]


@results.command(SHOW)
def build_tokens_show(draft: str | None, by: str) -> ShowPayload:
    if by not in GROUPINGS:
        raise UsageRefused(f"--by takes one of {', '.join(GROUPINGS)}, not {by!r}.")
    entries, skipped = read(_log.path())
    chunks = list(attribute(entries))
    if draft:
        chunks = _only(chunks, draft)
    lost = [c for c in chunks if c.draft is None] if by == "draft" else []
    groups: dict[str, list[Chunk]] = {}
    for chunk in chunks:
        if by != "draft" or chunk.draft is not None:
            groups.setdefault(_key(chunk, by), []).append(chunk)
    return ShowPayload(
        by=by,
        rows=_ordered([_row(key, found, by) for key, found in groups.items()], by),
        unattributed=_row("unattributed", lost, by) if lost else None,
        summary=_row("all", chunks, "all"),
        lines=len(entries) + skipped,
        skipped_lines=skipped,
        log=_from_root(_log.path()),
        drafts_dir=_from_root(config.DRAFTS_DIR),
    )


COLUMNS = "key | sessions | harnesses | input | output | total"
SESSION_COLUMNS = " | ended | harness | model | effort | skills"


def _line(row: TokensRow, by: str) -> str:
    total = f"{'≥ ' if row['lower_bound'] else ''}{row['total']:,}"
    total += " *" if row["includes_earlier"] else ""
    total += " †" if row["subagents_unknown"] else ""
    cells = [row["key"], f"{row['sessions']:,}", f"{row['harnesses']:,}"]
    cells += [f"{row['input']:,}", f"{row['output']:,}", total]
    if by == "session":
        ended = (row["ended"] or "")[:16].replace("T", " ")
        effort = row["effort"] or (NO_EFFORT if row["harness"] else "")
        cells += [ended, row["harness"] or "", row["model"] or "", effort]
        cells.append(", ".join(row["skills"]))
    return " | ".join(cells)


def _from_root(target: Path) -> str:
    try:
        return target.relative_to(config.PROJECT_ROOT).as_posix()
    except ValueError:
        return str(target)


def render_show(payload: ShowPayload) -> str:
    rows = [*payload["rows"], *([payload["unattributed"]] if payload["unattributed"] else [])]
    if not rows:
        text = "No token usage recorded.\n"
    else:
        by = payload["by"]
        table = [
            COLUMNS + (SESSION_COLUMNS if by == "session" else ""),
            *(_line(row, by) for row in [*rows, payload["summary"]]),
        ]
        noun = "line" if payload["lines"] == 1 else "lines"
        text = "\n".join([*table, f"{payload['lines']:,} {noun} in {payload['log']}"]) + "\n"
        text += f"* {INCLUDES_EARLIER}\n" if payload["summary"]["includes_earlier"] else ""
        text += f"† {SUBAGENTS_UNKNOWN}\n" if payload["summary"]["subagents_unknown"] else ""
    if payload["skipped_lines"]:
        text += f"{payload['skipped_lines']} unreadable log lines skipped.\n"
    return text
