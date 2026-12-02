"""`decide`: allow, deny or ask, for one tool call the agent is about to make.

The rules are docs/APPROVAL-MODEL.md's, first match wins. It reads a flag
only to ask more; the scope guard inside each command stays the last line."""

import re
import shlex
from dataclasses import dataclass
from itertools import takewhile
from pathlib import Path
from typing import Literal

from chitragupta.core.policy import cards, lines, rows
from chitragupta.core.policy.scope import VARIABLE, Scope

SCOPE_VARIABLE = VARIABLE

NETWORK = frozenset({"curl", "wget", "ssh", "scp", "rsync", "nc"})
GIT_NETWORK = frozenset(
    {"clone", "fetch", "pull", "push", "ls-remote", "remote", "submodule", "send-email"}
)
_GIT_VALUED = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace"})

# Verb position only: `figure sync` and `draft dossier init` are not these.
DENIED_VERBS = frozenset({"sync", "enrich", "init", "install", "webapp"})
DENIED_PAIRS = frozenset({("corpus", "sync")})

KNOWN_TOOLS = frozenset({"Agent", "TodoWrite", "Skill"})
AGENT_HOMES = (".claude", ".codex", ".agents", ".opencode")
SKILL_HOMES = (".claude", ".agents", ".opencode")

_WEBAPP_DIRECTORY = re.compile(r"(?:^|[\s/\\'\"=])\.webapp(?:[\s/\\'\"]|$)")

Verdict = Literal["allow", "deny", "ask"]


@dataclass(frozen=True)
class Command:
    line: str


@dataclass(frozen=True)
class ReadFile:
    path: str


@dataclass(frozen=True)
class WriteFile:
    path: str


@dataclass(frozen=True)
class Network:
    tool: str


@dataclass(frozen=True)
class Tool:
    name: str


Action = Command | ReadFile | WriteFile | Network | Tool


@dataclass(frozen=True)
class Layout:
    root: Path
    content: Path
    papers: Path
    bib: Path
    ledger: Path
    # mkdtemp's: a line naming it is refused, so its name must be unique.
    scope_dir: Path
    # The webapp's Codex home, named like the scope directory: its last part
    # is unique too.
    codex_home: Path | None = None


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    reason: cards.Reason
    message: str | None = None
    card: str | None = None
    grant: tuple[str, ...] | None = None
    row: int | None = None
    # `decide_all`'s, for several actions: each asking action's grant.
    joined: tuple[tuple[str, ...], ...] | None = None

    # What *for this conversation* stores; all held, the ask is *allow*.
    @property
    def grants(self) -> tuple[tuple[str, ...], ...]:
        if self.joined is not None:
            return self.joined
        return () if self.grant is None else (self.grant,)

    @property
    def answers(self) -> tuple[cards.Answer, ...]:
        return cards.answers(self.grants) if self.verdict == "ask" else ()


@dataclass(frozen=True)
class _Call:
    verb: str
    entry: tuple[str, ...]
    rest: tuple[str, ...]
    scope: Scope
    layout: Layout


def _allow(reason: cards.Reason, row: int | None = None) -> Decision:
    return Decision("allow", reason, row=row)


def _deny(reason: cards.Reason) -> Decision:
    return Decision("deny", reason, message=cards.MESSAGES[reason])


def _ask(reason: cards.Reason, grant: tuple[str, ...] | None = None, row=None) -> Decision:
    return Decision("ask", reason, card=cards.WHY[reason], grant=grant, row=row)


def decide(action: Action, scope: Scope, layout: Layout) -> Decision:
    match action:
        case Command(line):
            return _command(line, scope, layout)
        case ReadFile(path):
            return _read(_resolved(layout, path), layout)
        case WriteFile(path):
            return _write(_resolved(layout, path), layout)
        case Network():
            return _deny("network")
    return _tool(action.name)


def _resolved(layout: Layout, path: str) -> Path:
    return (layout.root / path).resolve()


def _within(path: Path, base: Path) -> bool:
    return path.is_relative_to(base.resolve())


# Case-folded, for the deny checks only: a case-insensitive file system
# must not let `.WEBAPP` past, and folding an allow check would widen it.
def _within_folded(path: Path, base: Path) -> bool:
    return Path(str(path).casefold()).is_relative_to(Path(str(base.resolve()).casefold()))


def _private(layout: Layout) -> list[Path]:
    return [layout.scope_dir] + ([] if layout.codex_home is None else [layout.codex_home])


def _owned(layout: Layout) -> list[Path]:
    return [*_private(layout), layout.content / ".webapp"]


def _webapp_owned(path: Path, layout: Layout) -> bool:
    return any(_within_folded(path, directory) for directory in _owned(layout))


def _read(path: Path, layout: Layout) -> Decision:
    if _webapp_owned(path, layout):
        return _deny("scope_file")
    roots = [layout.content, *(layout.root / home / "skills" for home in SKILL_HOMES)]
    if any(_within(path, root) for root in roots) or path == _resolved(layout, "AGENTS.md"):
        return _allow("read_root")
    return _ask("read_outside")


def _protected(path: Path, layout: Layout) -> bool:
    ledger = layout.ledger.resolve()
    return (
        path.suffix.lower() == ".bib"
        or _within_folded(path, layout.papers)
        or (
            str(path.parent).casefold() == str(ledger.parent).casefold()
            and path.name.casefold().startswith(ledger.name.casefold())
        )
        or any(_within_folded(path, layout.root / home) for home in AGENT_HOMES)
    )


def _write(path: Path, layout: Layout) -> Decision:
    if _webapp_owned(path, layout):
        return _deny("scope_file")
    if _protected(path, layout):
        return _deny("protected")
    return _ask("outside_scope", ("write", str(path)))


def _tool(name: str) -> Decision:
    if name in KNOWN_TOOLS:
        return _allow("known_tool")
    return _ask("unknown_tool")


def _names_variable(line: str) -> bool:
    variable = SCOPE_VARIABLE.casefold()
    named = max(text.casefold().count(variable) for text in lines.spellings(line))
    if not named:
        return False
    try:
        words = shlex.split(line)
    except ValueError:
        return True
    leading = takewhile(lines.ASSIGNMENT.match, words)
    assigned = sum(word.casefold().startswith(variable + "=") for word in leading)
    return named > assigned


def _names_webapp_files(line: str, layout: Layout) -> bool:
    forms = {f for d in _private(layout) for f in (str(d), d.as_posix(), str(d.resolve()), d.name)}
    for text in lines.spellings(line):
        if any(form.casefold() in text.casefold() for form in forms):
            return True
        if _WEBAPP_DIRECTORY.search(text.casefold()):
            return True
    return _names_variable(line)


def _git_subcommand(args: list[str]) -> str | None:
    words = iter(args)
    for word in words:
        if word in _GIT_VALUED:
            next(words, None)
        elif not word.startswith("-"):
            return word
    return None


def _network(line: str) -> bool:
    return any(
        program in NETWORK or (program == "git" and _git_subcommand(args) in GIT_NETWORK)
        for program, args in lines.programs(line)
    )


def _always_denied(line: str) -> bool:
    for words in lines.invocations(line):
        head = tuple(word.lower() for word in words if not word.startswith("-"))[:2]
        if head[:1] and (head[0] in DENIED_VERBS or head in DENIED_PAIRS):
            return True
    return False


def _command(line: str, scope: Scope, layout: Layout) -> Decision:
    if _names_webapp_files(line, layout):
        return _deny("scope_file")
    if _network(line):
        return _deny("network")
    if _always_denied(line):
        return _deny("always_denied")
    words = lines.plain(line)
    if words is None:
        return _ask("not_plain")
    read = _shell_read(line, layout)
    if read is not None:
        return read
    if words[:2] != ("python", "-m") or not words[2:3] or not words[2].startswith("chitragupta."):
        return _ask("other_program", ("line", line))
    entry = lines.entry(words)
    if entry is None:
        return _ask("unlisted", ("command", *words))
    call = _Call(rows.ENTRIES[entry], entry, words[len(entry) :], scope, layout)
    return _write_flags(_entry(rows.base_row(call.verb), call), call)


# A search descends, and an ignore file, a glob or the person's ripgrep
# config can take it into a hidden directory: one holding the webapp's
# files is never searched without a card.
def _searches_owned(program: str, path: Path, layout: Layout) -> bool:
    return program in ("grep", "rg") and any(
        _within_folded(directory.resolve(), path) for directory in _owned(layout)
    )


def _shell_read(line: str, layout: Layout) -> Decision | None:
    read = lines.read_line(line)
    if read is None:
        return None
    resolved = [_resolved(layout, path) for path in read[1]]
    decided = [_read(path, layout) for path in resolved]
    denied = [decision for decision in decided if decision.verdict == "deny"]
    if denied:
        return denied[0]
    searched = any(_searches_owned(read[0], path, layout) for path in resolved)
    if searched or any(decision.verdict != "allow" for decision in decided):
        return None
    return _allow("read_root")


def _bound(row: rows.Row, call: _Call, bound: str) -> bool:
    if row.draft_arg is None:
        return True
    if not call.rest:
        return False
    first = _resolved(call.layout, call.rest[0])
    draft = _resolved(call.layout, bound)
    if row.draft_arg == rows.DRAFT:
        return first == draft
    return first.is_relative_to(draft.parent / "figures")


def _listed(row: rows.Row, call: _Call) -> bool:
    bound = call.scope.draft
    return row.read or (bound is not None and row.draft and _bound(row, call, bound))


def _entry(base: rows.Row, call: _Call) -> Decision:
    if base.sign_off:
        return _ask("sign_off", row=base.number)
    if base.every_time:
        return _ask("every_time", row=base.number)
    if _listed(base, call):
        return _allow("listed", base.number)
    reason = "outside_scope" if base.draft else "unlisted"
    return _ask(reason, ("command", *call.entry), base.number)


def _carried(row: rows.Row, call: _Call) -> str | None:
    return next(
        (flag for flag in row.flags for word in call.rest if lines.abbreviates(word, flag)), None
    )


# Rule 7, on an ask with a grant too: a grant held for the base row must
# never cover a write mode the scope does not list.
def _write_flags(decided: Decision, call: _Call) -> Decision:
    if decided.verdict == "ask" and decided.grant is None:
        return decided
    flagged = [
        (row, option)
        for row in rows.rows_of(call.verb)
        if row.flags and not _listed(row, call) and (option := _carried(row, call))
    ]
    if not flagged:
        return decided
    human = next((row for row, _ in flagged if row.every_time), None)
    if human:
        return _ask("every_time", row=human.number)
    row, option = flagged[0]
    return _ask("write_flag", ("command", *call.entry, option), row.number)
