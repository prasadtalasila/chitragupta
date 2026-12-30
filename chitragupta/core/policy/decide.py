"""`decide`: allow, deny or ask, for one tool call the agent is about to make.

The rules are docs/APPROVAL-MODEL.md's, first match wins. It reads a flag only to ask more; the
scope guard inside each command stays the last line.
"""

from dataclasses import dataclass, replace
from pathlib import Path

from chitragupta.core.policy import (
    binding,
    cards,
    draft_paths,
    homes,
    lines,
    network,
    new_card,
    opencode,
    operands,
    reach,
    reading,
    reads,
    rejudged,
    rows,
    search_options,
    spelling,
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
    allow,
    ask,
    deny,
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


def _rebind(scope: Scope, bind: str, grant: tuple[str, ...] | None, row=None) -> Decision:
    reason: cards.Reason = "first_write" if scope.draft is None else "other_draft"
    card = cards.why(reason, bind, scope.draft)
    return Decision("ask", reason, card=card, grant=grant, row=row, bind=bind)


def decide(action: Action, scope: Scope, layout: Layout) -> Decision:
    match action:
        case Command(line):
            return _environment(line, _command(line, scope, layout))
        case ReadFile(path) | Search(path) | WriteFile(path) if state_home.named(path):
            return deny("scope_file")
        case ReadFile(path):
            wide = not homes.unexpanded(path, layout.home)
            return reads.read(reads.resolved(layout, path), layout, wide)
        case Search(path):
            return reads.read(reads.resolved(layout, path), layout, wide=False)
        case WriteFile(path, text):
            resolved = reads.resolved(layout, path)
            decided = _write(resolved, scope, layout)
            if decided.verdict == "ask" and scope.only_reads:
                return reading.hand_over(resolved, text, scope, layout) or decided
            asks = decided.verdict == "ask" and scope.terminal
            return allow("listed") if asks and new_card.writable(layout, path) else decided
        case Network():
            return deny("network")
    return _tool(action.name)


# Case-folded, for the deny checks only: a case-insensitive file system
# must not let `.WEBAPP` past, and folding an allow check would widen it.
def _within_folded(path: Path, base: Path) -> bool:
    return Path(str(path).casefold()).is_relative_to(Path(str(base.resolve()).casefold()))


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
        return deny("scope_file")
    if _protected(path, layout):
        return deny("protected")
    bind = draft_paths.draft_named(layout.roots, path)
    if scope.terminal:
        named = draft_paths.terminal_draft(layout.roots, path)
        bound = named and draft_paths.of(layout.roots, named)
    else:
        bound = draft_paths.of(layout.roots, scope.draft) if scope.draft else None
    if bound and draft_paths.file_writable(bound, path, scope.terminal):
        return allow("listed")
    grant = ("write", str(path))
    if bind is None or scope.terminal:
        return ask("outside_scope", grant)
    return _rebind(scope, bind, grant)


def _tool(name: str) -> Decision:
    if name in KNOWN_TOOLS:
        return allow("known_tool")
    return ask("unknown_tool")


def _always_denied(line: str) -> bool:
    for words in lines.invocations(line):
        head = tuple(word.lower() for word in words if not word.startswith("-"))[:3]
        # A refused leaf of two words, such as `config set`, is followed by its arguments.
        leaf = head in DENIED_LEAVES or head[:2] in DENIED_LEAVES
        if head and (head[0] in DENIED_VERBS or head[:2] in DENIED_PAIRS or leaf):
            return True
    return False


# Only after every rule: a line that could print the environment never
# turns a deny into an ask, and asks once only in place of anything else.
def _environment(line: str, decided: Decision) -> Decision:
    kept = decided.verdict == "deny" or not opencode.prints_environment(line)
    return decided if kept else ask("environment")


def _refused(line: str, layout: Layout) -> Decision | None:
    if reach.oversized(line):
        return deny("too_long")
    private_line = reach.private_line(line, layout)
    if private_line is not None:
        return deny(*private_line)
    if opencode.unplaced_search(line, layout):
        return deny("unplaced_search")
    if network.reaches(line):
        return deny("network")
    if _always_denied(line):
        return deny("always_denied")
    blocked = reach.blocked_word(spelling.literal_dollars(line), layout)
    if blocked is not None:
        return deny(*blocked)
    if _searched(line, layout) == "outside":
        return deny("search_action")
    return None


def _command(line: str, scope: Scope, layout: Layout) -> Decision:
    refused = _refused(line, layout)
    if refused is not None:
        return refused
    words = lines.command(line)
    if words is None:

        def judge(spelled: str) -> Decision:
            return _command(spelled, scope, layout)

        decided = rejudged.home_spelled(line, layout.home, judge)
        return decided or rejudged.trailed(line, scope, judge) or ask("not_plain")
    # Every rule that could deny it has passed: it reaches nothing private,
    # and it is a read only when every option on it is listed as one.
    searched = _searched(line, layout)
    if searched is not None:
        return reads.search(line, layout) if searched == "read" else ask("other_program")
    read = reads.shell_read(line, layout)
    if read is not None:
        return read
    if words[:2] != ("python", "-m") or not words[2:3] or not words[2].startswith("chitragupta."):
        return ask("other_program", ("line", line))
    if lines.help_line(words):
        return allow("listed")
    entry = lines.entry(words)
    if entry is None:
        return ask("unlisted", ("command", *words))
    call = _Call(rows.ENTRIES[entry], entry, words[len(entry) :], scope, layout)
    decided = _write_flags(_entry(rows.base_row(call.verb), call), call)
    return operands.held(call.rest, layout, decided)


def _searched(line: str, layout: Layout) -> str | None:
    if not opencode.searches(line):
        return None
    return search_options.judged(line, opencode.recursive, layout)


def _flag_values(rest: tuple[str, ...], flag: str) -> list[str | None]:
    found: list[str | None] = []
    for at, word in enumerate(rest):
        if lines.abbreviates(word, flag):
            _, equals, value = word.partition("=")
            found.append(value if equals else next(iter(rest[at + 1 : at + 2]), None))
    return found


# A row whose draft is its flag's value (`--log`): every value must be the bound draft or its
# dossier, as the guard holds it, so another draft asks here and is not refused there.
def _flag_bound(row: rows.Row, call: _Call, bound: str) -> bool:
    if not row.flags:
        return True
    paths = draft_paths.of(call.layout.roots, bound)
    named = [(flag[2:], value) for flag in row.flags for value in _flag_values(call.rest, flag)]
    if paths is None or not all(value for _, value in named):
        return False
    return all(
        binding.unbound(row.number, {name: str(reads.resolved(call.layout, value))}, paths) is None
        for name, value in named
    )


def _bound(row: rows.Row, call: _Call, bound: str) -> bool:
    if row.draft_arg is None:
        return _flag_bound(row, call, bound)
    if not call.rest:
        return False
    first = reads.resolved(call.layout, call.rest[0])
    draft = (call.layout.root / bound).resolve()
    if row.draft_arg == rows.DRAFT:
        return first == draft
    return first.is_relative_to(draft.parent / "figures")


# Offered only when the call, judged under that draft, writes nowhere else.
def _named(row: rows.Row, call: _Call) -> str | None:
    if row.draft_arg != rows.DRAFT or not call.rest or call.scope.terminal:
        return None
    bind = draft_paths.draft_named(call.layout.roots, reads.resolved(call.layout, call.rest[0]))
    if not terminal_rows.kept(call.layout, bind, terminal_rows.after_id(row, call.rest[1:])):
        return None
    under = replace(call, scope=Scope(bind))
    return bind if _listed(row, under) and not _flagged(under) else None


def _listed(row: rows.Row, call: _Call) -> bool:
    if row.read:
        return True
    if call.scope.terminal:
        first = call.rest and reads.resolved(call.layout, call.rest[0])
        return terminal_rows.listed(row, call.layout, first, call.rest[1:])
    bound = call.scope.draft
    return bound is not None and row.draft and _bound(row, call, bound)


def _entry(base: rows.Row, call: _Call) -> Decision:
    if base.sign_off:
        return ask("sign_off", row=base.number)
    if base.every_time:
        return ask("every_time", row=base.number)
    if base.filed_under_read and call.scope.only_reads:
        return replace(reading.command(call.rest, call.scope, call.layout), row=base.number)
    if _listed(base, call):
        return allow("listed", base.number)
    if base.draft and (bind := _named(base, call)):
        return _rebind(call.scope, bind, None, base.number)
    reason = "outside_scope" if base.draft else "unlisted"
    return ask(reason, ("command", *call.entry), base.number)


def _flagged(call: _Call) -> list[tuple[rows.Row, str]]:
    return [
        (row, option)
        for row in rows.rows_of(call.verb)
        if not _listed(row, call) and (option := rejudged.selected(row, call.rest)) is not None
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
        return ask("every_time", row=human.number)
    row, option = flagged[0]
    if row.draft and (bind := _named(row, call)):
        return _rebind(call.scope, bind, None, row.number)
    if not option:
        return ask("outside_scope", ("command", *call.entry), row.number)
    return ask("write_flag", ("command", *call.entry, option), row.number)
