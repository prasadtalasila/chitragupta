"""What `decide` judges and what it answers: one tool call's action, the project's layout it is
judged against, and the decision.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from chitragupta.core.policy import cards, draft_paths

Verdict = Literal["allow", "deny", "ask"]


@dataclass(frozen=True)
class Command:
    line: str


@dataclass(frozen=True)
class ReadFile:
    path: str


# A search tool's directory: it reaches whatever a pattern or a link under
# it names, so it is held to the narrower search roots.
@dataclass(frozen=True)
class Search:
    path: str


@dataclass(frozen=True)
class WriteFile:
    path: str
    # The whole text to be written, where the call gives it.
    text: str | None = field(default=None, compare=False, repr=False)


@dataclass(frozen=True)
class Network:
    tool: str


@dataclass(frozen=True)
class Tool:
    name: str


Action = Command | ReadFile | Search | WriteFile | Network | Tool


@dataclass(frozen=True)
class Layout:
    root: Path
    content: Path
    papers: Path
    bib: Path
    ledger: Path
    # A line naming it is refused, so its name must be unique (mkdtemp's).
    scope_dir: Path
    drafts: Path
    dossiers: Path
    rendered: Path
    review: Path
    # Denied, and so is every other project's beside it.
    runtime_dir: Path
    # Its last part must be unique too.
    codex_home: Path | None = None
    # For `~` and `$HOME`, and every Codex home it holds: each is denied whole.
    home: Path | None = None
    codex_dirs: tuple[Path, ...] = ()
    # One for every project: a line naming its last part is refused too.
    opencode_home: Path | None = None
    # The person's OpenCode data and config directories, denied whole.
    opencode_dirs: tuple[Path, ...] = ()
    # The author's reader cards and the samples; only the terminal sets them.
    reader_cards: Path | None = None
    sample_cards: Path | None = None
    # A terminal session's working directory; the webapp never sets it.
    cwd: Path | None = None

    @property
    def base(self) -> Path:
        return self.root if self.cwd is None else self.cwd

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
    # One grant per asking action.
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


def allow(reason: cards.Reason, row: int | None = None) -> Decision:
    return Decision("allow", reason, row=row)


def deny(reason: cards.Reason, word: str = "") -> Decision:
    return Decision("deny", reason, message=cards.message(reason, word))


def ask(reason: cards.Reason, grant: tuple[str, ...] | None = None, row=None) -> Decision:
    card = " ".join(filter(None, (cards.why(reason), cards.ROW_NOTES.get(row))))
    return Decision("ask", reason, card=card, grant=grant, row=row)
