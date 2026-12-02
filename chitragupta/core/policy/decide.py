"""`decide`: allow, deny or ask, for one tool call the agent is about to make.

The rules are docs/APPROVAL-MODEL.md's, first match wins. It reads a flag
only to ask more; the scope guard inside each command stays the last line."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from chitragupta.core.policy import cards, draft_paths, homes, lines, rows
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
DENIED_LEAVES = frozenset(tuple(row.verb.split()) for row in rows.ROWS if row.refused)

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
    drafts: Path
    dossiers: Path
    rendered: Path
    review: Path
    # `content/.webapp/`: denied like the scope directory.
    runtime: Path
    # The webapp's Codex home, named like the scope directory: its last part
    # is unique too.
    codex_home: Path | None = None
    # The person's home directory, for `~` and `$HOME`, and every Codex home
    # it holds: each is denied whole, whichever project's it is.
    home: Path | None = None
    codex_dirs: tuple[Path, ...] = ()

    @property
    def roots(self) -> draft_paths.Roots:
        return draft_paths.Roots(self.root, self.drafts, self.dossiers, self.rendered, self.review)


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
    # The draft *for this draft* would bind; `decide` under it allows.
    bind: str | None = None

    # What *for this conversation* stores; all held, the ask is *allow*.
    @property
    def grants(self) -> tuple[tuple[str, ...], ...]:
        if self.joined is not None:
            return self.joined
        return () if self.grant is None else (self.grant,)

    @property
    def answers(self) -> tuple[cards.Answer, ...]:
        return cards.answers(self.grants, self.bind) if self.verdict == "ask" else ()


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
    return Decision("ask", reason, card=cards.why(reason), grant=grant, row=row)


def _rebind(scope: Scope, bind: str, grant: tuple[str, ...] | None, row=None) -> Decision:
    reason: cards.Reason = "first_write" if scope.draft is None else "other_draft"
    card = cards.why(reason, bind, scope.draft)
    return Decision("ask", reason, card=card, grant=grant, row=row, bind=bind)


def decide(action: Action, scope: Scope, layout: Layout) -> Decision:
    match action:
        case Command(line):
            return _command(line, scope, layout)
        case ReadFile(path):
            return _read(_resolved(layout, path), layout)
        case WriteFile(path):
            return _write(_resolved(layout, path), scope, layout)
        case Network():
            return _deny("network")
    return _tool(action.name)


def _resolved(layout: Layout, path: str) -> Path:
    return (layout.root / homes.expanded(path, layout.home)).resolve()


def _within(path: Path, base: Path) -> bool:
    return path.is_relative_to(base.resolve())


# Case-folded, for the deny checks only: a case-insensitive file system
# must not let `.WEBAPP` past, and folding an allow check would widen it.
def _within_folded(path: Path, base: Path) -> bool:
    return Path(str(path).casefold()).is_relative_to(Path(str(base.resolve()).casefold()))


def _private(layout: Layout) -> list[Path]:
    return [layout.scope_dir] + ([] if layout.codex_home is None else [layout.codex_home])


def _owned(layout: Layout) -> list[Path]:
    return [*_private(layout), layout.runtime]


def _webapp_owned(path: Path, layout: Layout) -> bool:
    owned = any(_within_folded(path, directory) for directory in _owned(layout))
    return owned or homes.in_codex_dirs(path, layout.codex_dirs)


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
        or homes.root_instructions(path, layout.root)
    )


def _write(path: Path, scope: Scope, layout: Layout) -> Decision:
    if _webapp_owned(path, layout):
        return _deny("scope_file")
    if _protected(path, layout):
        return _deny("protected")
    bound = draft_paths.of(layout.roots, scope.draft) if scope.draft else None
    if bound is not None and draft_paths.file_writable(bound, path):
        return _allow("listed")
    grant = ("write", str(path))
    bind = draft_paths.draft_named(layout.roots, path)
    return _ask("outside_scope", grant) if bind is None else _rebind(scope, bind, grant)


def _tool(name: str) -> Decision:
    if name in KNOWN_TOOLS:
        return _allow("known_tool")
    return _ask("unknown_tool")


def _names_webapp_files(line: str, layout: Layout) -> bool:
    forms = {f for d in _private(layout) for f in (str(d), d.as_posix(), str(d.resolve()), d.name)}
    runtime = layout.runtime
    forms |= {str(runtime), runtime.as_posix(), str(runtime.resolve())}
    for text in lines.spellings(line):
        if any(form.casefold() in text.casefold() for form in forms):
            return True
        if _WEBAPP_DIRECTORY.search(text.casefold()):
            return True
    if homes.names_variable(line, SCOPE_VARIABLE) or homes.names_codex_variable(line):
        return True
    if homes.names_codex_segment(line):
        return True
    dirs = layout.codex_dirs
    return bool(dirs) and homes.names_codex_dirs(line, layout.root, layout.home, dirs)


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
        head = tuple(word.lower() for word in words if not word.startswith("-"))[:3]
        if head and (head[0] in DENIED_VERBS or head[:2] in DENIED_PAIRS or head in DENIED_LEAVES):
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
    if lines.searches(words):
        return _ask("read_outside")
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


def _shell_read(line: str, layout: Layout) -> Decision | None:
    read = lines.read_line(line)
    if read is None:
        return None
    resolved = [_resolved(layout, path) for path in read[1]]
    decided = [_read(path, layout) for path in resolved]
    denied = [decision for decision in decided if decision.verdict == "deny"]
    if denied:
        return denied[0]
    # A `grep` on a directory recurses where GREP_OPTIONS still counts.
    if read[0] == "grep" and any(path.is_dir() for path in resolved):
        return _ask("read_outside")
    if any(decision.verdict != "allow" for decision in decided):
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


# The draft a row's first word names, which *for this draft* would bind.
def _named(row: rows.Row, call: _Call) -> str | None:
    if row.draft_arg != rows.DRAFT or not call.rest:
        return None
    return draft_paths.draft_named(call.layout.roots, _resolved(call.layout, call.rest[0]))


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
    if base.draft and (bind := _named(base, call)):
        return _rebind(call.scope, bind, None, base.number)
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
    if row.draft and (bind := _named(row, call)):
        return _rebind(call.scope, bind, None, row.number)
    return _ask("write_flag", ("command", *call.entry, option), row.number)
