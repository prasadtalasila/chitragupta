"""`outline.md`: the human's own outline for a single-draft dossier. Its `queries:` are run verbatim
by a genre skill. Reads and validates only; it never applies to a book unit.
"""

import hashlib
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TypedDict

from chitragupta.core.progname import prog_for
from chitragupta.core import results
from chitragupta.core.draft.dossier_files import OUTLINE_MD, _resolve_dossier, draft_relpath
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Positional
from chitragupta.core.refusals import NotFound

# Level 2 or deeper: matching `#` would give a leading title a bogus empty section.
_HEADING = re.compile(r"^(#{2,6})\s+(.*)$")
_BRIEF = re.compile(r"^brief:\s*(.*)$", re.IGNORECASE)
_CLAIM = re.compile(r"^claim:\s*(.*)$", re.IGNORECASE)
_QUERIES_LABEL = re.compile(r"^queries:\s*$", re.IGNORECASE)
_QUERY_ITEM = re.compile(r"^-\s+(.*)$")
_PICKS_LABEL = re.compile(r"^picks:\s*$", re.IGNORECASE)
# One line per pick: a backticked citekey, its page or `?`, and the span verbatim.
PICK_ENTRY = re.compile(r"^- `([^`\s]+)`, p\. (\d+|\?): (\S.*)$")


@dataclass(frozen=True)
class Pick:
    citekey: str
    page: int | None
    span: str


@dataclass
class OutlineSection:
    """`brief` is steering, `claim` content to ground, and `queries` are run verbatim."""

    heading: str
    brief: str = ""
    claims: list[str] = field(default_factory=list)
    queries: list[str] = field(default_factory=list)
    picks: list[Pick] = field(default_factory=list)


def declares_something(section: OutlineSection) -> bool:
    return bool(section.brief or section.claims or section.queries or section.picks)


@dataclass
class OutlineProblem:
    heading: str
    problem: str


@dataclass
class Outline:
    sections: "dict[str, OutlineSection]" = field(default_factory=dict)
    problems: list[OutlineProblem] = field(default_factory=list)


class _Parser:
    """`mode` is the label accumulating prose; `buffer` holds its lines until flushed."""

    def __init__(self) -> None:
        self.result = Outline()
        self.section: "OutlineSection | None" = None
        self.mode: "str | None" = None
        self.buffer: list[str] = []
        self.in_comment = False

    def flush(self) -> None:
        if self.section is not None and self.mode is not None:
            block = "\n".join(self.buffer).strip()
            if self.mode == "brief":
                self.section.brief = block
            elif self.mode == "claim" and block:
                self.section.claims.append(block)
        self.buffer = []

    def start_heading(self, heading: str) -> None:
        self.flush()
        self.section = OutlineSection(heading=heading)
        self.result.sections[heading] = self.section
        self.mode = None

    def start_brief(self, first: str) -> None:
        self.flush()
        if self.section.brief:
            self.problem("more than one brief: block")
        self.mode = "brief"
        self.buffer = [first] if first else []

    def start_claim(self, first: str) -> None:
        self.flush()
        self.mode = "claim"
        self.buffer = [first] if first else []

    def start_queries(self) -> None:
        self.flush()
        self.mode = "queries"

    def add_query_line(self, line: str) -> None:
        # `line` is already rstripped, so the group is never empty.
        item = _QUERY_ITEM.match(line)
        if item:
            self.section.queries.append(item.group(1))
        elif line.strip():
            self.problem(f"queries: expects a `- ` bullet, not {line!r}")

    def add_pick_line(self, line: str) -> None:
        entry = PICK_ENTRY.match(line)
        if entry:
            page = None if entry.group(2) == "?" else int(entry.group(2))
            self.section.picks.append(Pick(entry.group(1), page, entry.group(3)))
        elif line.strip():
            self.problem(f"picks: expects - `<citekey>`, p. <page or ?>: <span>, not {line!r}")

    def add_line(self, raw_line: str, line: str) -> None:
        if self.mode in ("brief", "claim"):
            self.buffer.append(raw_line)
        elif line.strip():
            self.problem(f"unrecognised line: {line!r}")

    def problem(self, text: str) -> None:
        self.problem_for(self.section.heading, text)

    def problem_for(self, heading: str, text: str) -> None:
        self.result.problems.append(OutlineProblem(heading, text))

    def dispatch(self, raw_line: str) -> None:
        line = raw_line.rstrip()
        if self.consume_comment(line):
            return
        heading_match = _HEADING.match(line)
        if heading_match:
            self.start_heading(heading_match.group(2).strip())
        elif self.section is None:
            return  # preamble before the first heading -- a title, a comment
        elif brief_match := _BRIEF.match(line):
            self.start_brief(brief_match.group(1))
        elif claim_match := _CLAIM.match(line):
            self.start_claim(claim_match.group(1))
        elif _QUERIES_LABEL.match(line):
            self.start_queries()
        elif _PICKS_LABEL.match(line):
            self.flush()
            self.mode = "picks"
        elif self.mode == "queries":
            self.add_query_line(line)
        elif self.mode == "picks":
            self.add_pick_line(line)
        else:
            self.add_line(raw_line, line)

    def consume_comment(self, line: str) -> bool:
        """True if swallowed as part of a (possibly multi-line) HTML comment, so structure-shaped
        lines inside one never reach dispatch.
        """
        if self.in_comment:
            if "-->" in line:
                self.in_comment = False
            return True
        stripped = line.lstrip()
        if stripped.startswith("<!--"):
            if "-->" not in stripped[4:]:
                self.in_comment = True
            return True
        return False

    def finish(self) -> Outline:
        self.flush()
        for heading, section in self.result.sections.items():
            if not declares_something(section):
                self.problem_for(heading, "nothing declared: no brief:, claim:, queries: or picks:")
        return self.result


def parse(text: str) -> Outline:
    """Advisory about *shape*: a heading that declares nothing is reported."""
    parser = _Parser()
    for raw_line in text.splitlines():
        parser.dispatch(raw_line)
    return parser.finish()


class PickEntry(TypedDict):
    citekey: str
    page: int | None
    span: str
    digest: str


class OutlineSectionEntry(TypedDict):
    heading: str
    brief: str
    claims: list[str]
    queries: list[str]
    picks: list[PickEntry]


class OutlineProblemEntry(TypedDict):
    heading: str
    problem: str


class DossierOutlinePayload(Envelope, results.Noted):
    outline: str
    check: bool
    sections: list[OutlineSectionEntry]
    problems: list[OutlineProblemEntry]


def span_digest(span: str) -> str:
    """What `dossier drop-pick` names a pick by, with its citekey."""
    return hashlib.sha256(span.encode("utf-8")).hexdigest()[:12]


def _entry(section: OutlineSection) -> OutlineSectionEntry:
    picks = [PickEntry(**asdict(pick), digest=span_digest(pick.span)) for pick in section.picks]
    return OutlineSectionEntry(**asdict(section) | {"picks": picks})


OUTLINE = Invocation(
    "draft dossier outline", Positional("draft", kind="path"), Flag("check", "--check")
)


@results.command(OUTLINE)
def build_dossier_outline(draft: str, *, check: bool = False) -> DossierOutlinePayload:
    target = _resolve_dossier(Path(draft))
    path = target / OUTLINE_MD
    if not path.is_file():
        raise NotFound(
            f"No {OUTLINE_MD} in {draft_relpath(target)}. Create one with "
            f"`{prog_for('draft')} dossier init {draft} --genre <genre> --outline`."
        )
    outline = parse(path.read_text(encoding="utf-8"))
    return DossierOutlinePayload(
        outline=draft_relpath(path),
        check=check,
        sections=[_entry(section) for section in outline.sections.values()],
        problems=[OutlineProblemEntry(**asdict(problem)) for problem in outline.problems],
    )


def dossier_outline_verdict(payload: DossierOutlinePayload) -> int:
    return 1 if payload["problems"] else 0
