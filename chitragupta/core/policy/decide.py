"""`decide`: allow, deny or ask, for one tool call the agent is about to make.

The rules are docs/APPROVAL-MODEL.md's, first match wins. It reads a flag
only to ask more; the scope guard inside each command stays the last line."""

from dataclasses import dataclass, replace
from pathlib import Path

from chitragupta.core.policy import (
    cards,
    draft_paths,
    homes,
    lines,
    network,
    opencode,
    reach,
    rows,
    search_options,
    state_home,
    terminal_rows,
)
from chitragupta.core.policy.actions import (
    Action,
    Command,
    Decision,
    Layout,
    Network,
    ReadFile,
    Search,
    WriteFile,
)
from chitragupta.core.policy.scope import VARIABLE, Scope

SCOPE_VARIABLE = VARIABLE


# Verb position only: `figure sync` and `draft dossier init` are not these.
DENIED_VERBS = frozenset({"sync", "enrich", "init", "install", "webapp"})
DENIED_PAIRS = frozenset({("corpus", "sync")})
DENIED_LEAVES = frozenset(tuple(row.verb.split()) for row in rows.ROWS if row.refused)

KNOWN_TOOLS = frozenset({"Agent", "TodoWrite", "Skill"})
AGENT_HOMES = (".claude", ".codex", ".agents", ".opencode")


@dataclass(frozen=True)
class _Call:
    verb: str
    entry: tuple[str, ...]
    rest: tuple[str, ...]
    scope: Scope
    layout: Layout


def _allow(reason: cards.Reason, row: int | None = None) -> Decision:
    return Decision("allow", reason, row=row)


def _deny(reason: cards.Reason, word: str = "") -> Decision:
    return Decision("deny", reason, message=cards.message(reason, word))


def _ask(reason: cards.Reason, grant: tuple[str, ...] | None = None, row=None) -> Decision:
    card = " ".join(filter(None, (cards.why(reason), cards.ROW_NOTES.get(row))))
    return Decision("ask", reason, card=card, grant=grant, row=row)


def _rebind(scope: Scope, bind: str, grant: tuple[str, ...] | None, row=None) -> Decision:
    reason: cards.Reason = "first_write" if scope.draft is None else "other_draft"
    card = cards.why(reason, bind, scope.draft)
    return Decision("ask", reason, card=card, grant=grant, row=row, bind=bind)


def decide(action: Action, scope: Scope, layout: Layout) -> Decision:
    match action:
        case Command(line):
            return _environment(line, _command(line, scope, layout))
        case ReadFile(path) | Search(path) | WriteFile(path) if state_home.named(path):
            return _deny("scope_file")
        case ReadFile(path):
            wide = not homes.unexpanded(path, layout.home)
            return _read(_resolved(layout, path), layout, wide)
        case Search(path):
            return _read(_resolved(layout, path), layout, wide=False)
        case WriteFile(path):
            return _write(_resolved(layout, path), scope, layout)
        case Network():
            return _deny("network")
    return _tool(action.name)


def _resolved(layout: Layout, path: str) -> Path:
    return (layout.base / homes.expanded(path, layout.home)).resolve()


def _within(path: Path, base: Path) -> bool:
    return path.is_relative_to(base.resolve())


# Case-folded, for the deny checks only: a case-insensitive file system
# must not let `.WEBAPP` past, and folding an allow check would widen it.
def _within_folded(path: Path, base: Path) -> bool:
    return Path(str(path).casefold()).is_relative_to(Path(str(base.resolve()).casefold()))


# A search, or a path holding an expansion the harness may make where the
# policy does not, keeps to the search roots.
def _read(path: Path, layout: Layout, wide: bool = True) -> Decision:
    if reach.private_path(path, layout):
        return _deny("scope_file")
    if reach.secret_file(path, layout):
        shown = path.relative_to(layout.root.resolve()) if _within(path, layout.root) else path
        return _deny("secret_file", shown.as_posix())
    roots = reach.read_roots(layout) if wide else reach.search_roots(layout)
    if any(_within(path, root) for root in roots) or path == (layout.root / "AGENTS.md").resolve():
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
        or opencode.root_config(path, layout.root)
    )


def _write(path: Path, scope: Scope, layout: Layout) -> Decision:
    if reach.private_path(path, layout):
        return _deny("scope_file")
    if _protected(path, layout):
        return _deny("protected")
    bind = draft_paths.draft_named(layout.roots, path)
    if scope.terminal:
        named = draft_paths.terminal_draft(layout.roots, path)
        bound = named and draft_paths.of(layout.roots, named)
    else:
        bound = draft_paths.of(layout.roots, scope.draft) if scope.draft else None
    if bound and draft_paths.file_writable(bound, path, scope.terminal):
        return _allow("listed")
    grant = ("write", str(path))
    if bind is None or scope.terminal:
        return _ask("outside_scope", grant)
    return _rebind(scope, bind, grant)


def _tool(name: str) -> Decision:
    if name in KNOWN_TOOLS:
        return _allow("known_tool")
    return _ask("unknown_tool")


def _always_denied(line: str) -> bool:
    for words in lines.invocations(line):
        head = tuple(word.lower() for word in words if not word.startswith("-"))[:3]
        if head and (head[0] in DENIED_VERBS or head[:2] in DENIED_PAIRS or head in DENIED_LEAVES):
            return True
    return False


# Only after every rule: a line that could print the environment never
# turns a deny into an ask, and asks once only in place of anything else.
def _environment(line: str, decided: Decision) -> Decision:
    if decided.verdict == "deny" or not opencode.prints_environment(line):
        return decided
    return _ask("environment")


def _refused(line: str, layout: Layout) -> Decision | None:
    if reach.oversized(line):
        return _deny("too_long")
    private_line = reach.private_line(line, layout)
    if private_line is not None:
        return _deny(*private_line)
    if opencode.unplaced_search(line, layout):
        return _deny("unplaced_search")
    if network.reaches(line):
        return _deny("network")
    if _always_denied(line):
        return _deny("always_denied")
    blocked = reach.blocked_word(lines.literal_dollars(line), layout)
    if blocked is not None:
        return _deny(*blocked)
    if _searched(line, layout) == "outside":
        return _deny("search_action")
    return None


def _command(line: str, scope: Scope, layout: Layout) -> Decision:
    refused = _refused(line, layout)
    if refused is not None:
        return refused
    words = lines.command(line)
    if words is None:
        return _home_spelled(line, scope, layout) or _trailed(line, scope, layout)
    # Every rule that could deny it has passed: it reaches nothing private,
    # and it is a read only when every option on it is listed as one.
    searched = _searched(line, layout)
    if searched is not None:
        return _search(line, layout) if searched == "read" else _ask("other_program")
    read = _shell_read(line, layout)
    if read is not None:
        return read
    if words[:2] != ("python", "-m") or not words[2:3] or not words[2].startswith("chitragupta."):
        return _ask("other_program", ("line", line))
    if lines.help_line(words):
        return _allow("listed")
    entry = lines.entry(words)
    if entry is None:
        return _ask("unlisted", ("command", *words))
    call = _Call(rows.ENTRIES[entry], entry, words[len(entry) :], scope, layout)
    return _write_flags(_entry(rows.base_row(call.verb), call), call)


# A `~/` path is judged as the path it names; only an allow or a deny
# carries over, so no grant is offered on a line the person never saw.
def _home_spelled(line: str, scope: Scope, layout: Layout) -> Decision | None:
    spelled = lines.home_expanded(line, layout.home)
    if spelled is None:
        return None
    decided = _command(spelled, scope, layout)
    return decided if decided.verdict in ("allow", "deny") else None


# Judged as the plain line before the trailer, and only a read's allow
# carries over: an ask's grant would cover the line without what it pipes
# into, and a write cut short by the pipe would still exit 0.
def _trailed(line: str, scope: Scope, layout: Layout) -> Decision:
    bare = lines.untrailed(line)
    words = None if bare is None else lines.command(bare)
    if bare is None or words is None:
        return _ask("not_plain")
    decided = _command(bare, scope, layout)
    if decided.verdict == "allow" and not _writes(words, scope):
        return decided
    return _ask("not_plain")


# The guard's facts, read from the words: a row that is not a read may
# hold, and an always-filing aid files under every scope but `read`.
def _writes(words: tuple[str, ...], scope: Scope) -> bool:
    entry = lines.entry(words)
    if entry is None or lines.help_line(words):
        return False
    rest = words[len(entry) :]
    filing = scope.draft is not None or scope.terminal or scope.unrestricted
    return any(
        _may_hold(row, rest)
        for row in rows.rows_of(rows.ENTRIES[entry])
        if row.tier != 1 and (filing or not row.unfiled_under_read)
    )


# A flag row holds when one of its flags is carried; a row asking for a
# flag's absence holds unless it is carried and no `--` could make it an
# operand; any other row is taken to hold.
def _may_hold(row: rows.Row, rest: tuple[str, ...]) -> bool:
    if row.flags:
        return any(lines.abbreviates(word, flag) for flag in row.flags for word in rest)
    absent = [f"--{name.replace('_', '-')}" for name, wanted in row.when.items() if wanted is False]
    if not absent or "--" in rest:
        return True
    return not any(lines.abbreviates(word, flag) for flag in absent for word in rest)


# A recursive read line allows only where every start's whole tree, walked
# with its links, stays in the project and holds no secret file.
def _search(line: str, layout: Layout) -> Decision:
    read = lines.read_line(line)
    if read is None:
        return _ask("read_outside")
    resolved = [_resolved(layout, path) for path in read[1]]
    decided = [_read(path, layout, wide=False) for path in resolved]
    denied = [decision for decision in decided if decision.verdict == "deny"]
    if denied:
        return denied[0]
    if all(d.verdict == "allow" for d in decided) and all(
        reach.search_stays(path, layout) for path in resolved
    ):
        return _allow("read_root")
    return _ask("read_outside")


def _searched(line: str, layout: Layout) -> str | None:
    if not opencode.searches(line):
        return None
    return search_options.judged(line, opencode.recursive, layout)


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
    draft = (call.layout.root / bound).resolve()
    if row.draft_arg == rows.DRAFT:
        return first == draft
    return first.is_relative_to(draft.parent / "figures")


# The draft a row's first word names, which *for this draft* would bind,
# offered only when the call, judged under it, writes nowhere else.
def _named(row: rows.Row, call: _Call) -> str | None:
    if row.draft_arg != rows.DRAFT or not call.rest or call.scope.terminal:
        return None
    bind = draft_paths.draft_named(call.layout.roots, _resolved(call.layout, call.rest[0]))
    if not terminal_rows.kept(call.layout, bind, call.rest[1:]):
        return None
    under = replace(call, scope=Scope(bind))
    return bind if _listed(row, under) and not _flagged(under) else None


def _listed(row: rows.Row, call: _Call) -> bool:
    if row.read:
        return True
    if call.scope.terminal:
        first = call.rest and _resolved(call.layout, call.rest[0])
        return terminal_rows.listed(row, call.layout, first, call.rest[1:])
    bound = call.scope.draft
    return bound is not None and row.draft and _bound(row, call, bound)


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


def _flagged(call: _Call) -> list[tuple[rows.Row, str]]:
    return [
        (row, option)
        for row in rows.rows_of(call.verb)
        if row.flags and not _listed(row, call) and (option := _carried(row, call))
    ]


# Rule 7, on an ask with a grant too: a grant held for the base row must
# never cover a write mode the scope does not list.
def _write_flags(decided: Decision, call: _Call) -> Decision:
    if decided.verdict == "ask" and decided.grant is None:
        return decided
    flagged = _flagged(call)
    if not flagged:
        return decided
    human = next((row for row, _ in flagged if row.every_time), None)
    if human:
        return _ask("every_time", row=human.number)
    row, option = flagged[0]
    if row.draft and (bind := _named(row, call)):
        return _rebind(call.scope, bind, None, row.number)
    return _ask("write_flag", ("command", *call.entry, option), row.number)
