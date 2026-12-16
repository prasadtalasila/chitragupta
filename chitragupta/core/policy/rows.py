"""The tier table of plans/1269-tier-table.md as data: one row per command,
and one per mode a flag selects that changes what the command writes."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Literal

Tier = Literal[1, 2, 3, 4, "X"]

DRAFT = "{draft}"
FIGURES = "{figures}"


@dataclass(frozen=True)
class Row:
    number: int
    verb: str
    tier: Tier
    # The builder's argument -> state: a bool means truthy or falsy, a
    # string means equal. The verb's base row has none and always applies.
    when: Mapping[str, object] = field(default_factory=lambda: MappingProxyType({}))
    when_any: tuple[str, ...] = ()
    read: bool = False
    draft: bool = False
    draft_arg: str | None = None
    unfiled_under_read: bool = False
    every_time: bool = False
    sign_off: bool = False
    # Denied to the agent whatever its tier: a person's click runs it.
    refused: bool = False
    flags: tuple[str, ...] = ()

    @property
    def base(self) -> bool:
        return not self.when and not self.when_any

    @property
    def always_denied(self) -> bool:
        return self.tier in (3, "X") or self.refused

    @property
    def entry(self) -> str | None:
        if self.always_denied:
            return None
        layer, _, rest = self.verb.partition(" ")
        return f"python -m chitragupta.{layer} {rest}".rstrip()


def _when(**state: object) -> Mapping[str, object]:
    return MappingProxyType(state)


_RD = {"read": True, "draft": True}
_D = {"draft": True}
_DD = {"draft": True, "draft_arg": DRAFT}
_DF = {"draft": True, "draft_arg": FIGURES}
_UNFILED = {**_RD, "unfiled_under_read": True}
_HUMAN = {"every_time": True}
_W = {"when": _when(write=True), "flags": ("--write",)}
_PARTS = ("glossary", "notation", "index", "solutions")
_PART_FLAGS = tuple(f"--{part}" for part in _PARTS)

ROWS = (
    Row(1, "corpus sync", 3),
    Row(2, "corpus sync", 3, _when(reparse=True), flags=("--reparse",)),
    Row(3, "corpus sync", 3, _when(remove_stale=True), flags=("--remove-stale",)),
    Row(4, "corpus ledger", 1, **_RD),
    Row(5, "corpus topics", 1, **_RD),
    Row(6, "corpus discover", 1, **_RD),
    Row(7, "corpus discover", 2, _when(out=True), flags=("--out",)),
    Row(10, "draft gate", 1, **_RD),
    Row(11, "draft dossier init", 4, **_DD),
    Row(12, "draft dossier init", 4, _when(outline=True), flags=("--outline",), **_DD),
    Row(13, "draft dossier status", 1, **_RD),
    Row(14, "draft dossier mark-revision", 4, **_DD),
    Row(15, "draft dossier apply-renames", 4, **_DD),
    Row(16, "draft dossier snapshot", 4, **_DD),
    Row(17, "draft dossier versions", 1, **_RD),
    Row(18, "draft dossier stamp", 4, **_DD),
    Row(19, "draft dossier sections", 1, **_RD),
    Row(20, "draft dossier sections", 2, **_W, **_DD),
    Row(21, "draft dossier prune", 1, **_DD),
    Row(22, "draft dossier prune", 4, _when(apply=True), flags=("--apply",), **_DD),
    Row(23, "draft dossier outline", 1, **_RD),
    Row(24, "draft dossier brief", 1, **_RD),
    Row(25, "draft dossier set-language", 4, **_HUMAN),
    Row(26, "draft dossier acronyms-suggest", 1, **_RD),
    Row(27, "draft dossier acronyms-suggest", 4, _when(apply=True), flags=("--apply",), **_HUMAN),
    Row(28, "draft dossier check-evidence", 1, **_RD),
    Row(29, "draft dossier list", 1, **_RD),
    Row(30, "draft dossier export", 2, **_HUMAN),
    Row(31, "draft dossier restore", 1),
    Row(32, "draft dossier restore", 4, _when(force=True), flags=("--force",), **_HUMAN),
    Row(33, "draft retrieve search", 1, **_RD),
    Row(34, "draft retrieve search", 4, _when(log=True), flags=("--log",), **_D),
    Row(35, "draft retrieve evidence", 1, **_RD),
    Row(36, "draft retrieve evidence", 4, _when(log=True), flags=("--log",), **_D),
    Row(37, "draft references", 4, **_DD),
    Row(38, "draft evidence", 2, **_DD),
    Row(39, "draft render", 2, **_DD),
    Row(40, "draft style", 1, **_RD),
    Row(41, "draft spec init", 4, **_HUMAN),
    Row(42, "draft spec show", 1, **_RD),
    Row(43, "draft spec sign", 4, sign_off=True),
    Row(44, "draft spec status", 1, **_RD),
    Row(45, "draft spec align", 1, **_RD),
    # The base row is the write, so a held grant never covers the book track.
    Row(46, "draft spec seed", 1, _when(dry_run=True)),
    Row(47, "draft spec seed", 4, **_HUMAN),
    Row(48, "draft unit contract", 1, **_RD),
    Row(49, "draft unit accept", 4, sign_off=True),
    Row(50, "draft unit status", 1, **_RD),
    Row(51, "draft registry build", 2, **_HUMAN),
    Row(52, "draft registry build", 2, when_any=_PARTS, flags=_PART_FLAGS, **_HUMAN),
    Row(53, "draft registry index", 2, **_HUMAN),
    Row(54, "draft registry check", 1, **_RD),
    Row(55, "draft registry excerpt", 1, **_RD),
    Row(56, "draft tldr write", 4),
    Row(57, "draft tldr show", 1, **_RD),
    Row(58, "draft figures", 1, **_RD),
    Row(59, "draft diff", 2, **_DD),
    Row(60, "draft diff", 2, _when(output_format="pdf"), flags=("--format",), **_DD),
    Row(61, "review provenance", 2, **_UNFILED),
    Row(62, "review verbatim overlap", 1, **_RD),
    Row(63, "review verbatim scan", 1, **_RD),
    Row(64, "review verbatim scan", 2, **_W, **_DD),
    Row(65, "review verbatim recheck", 1, **_RD),
    Row(66, "review verbatim locate", 1, **_RD),
    Row(67, "review coverage", 1, **_RD),
    Row(68, "review coverage", 2, **_W, **_DD),
    Row(69, "review synthesis", 1, **_RD),
    Row(70, "review synthesis", 2, **_W, **_DD),
    Row(71, "review figure", 1, **_RD),
    Row(72, "review figure", 2, **_W, **_DD),
    Row(73, "review uncited", 1, **_RD),
    Row(74, "review uncited", 2, **_W, **_DD),
    Row(75, "review quotation", 1, **_RD),
    Row(76, "review quotation", 2, **_W, **_DD),
    Row(77, "review support", 1, **_RD),
    Row(78, "review support", 2, **_W, **_DD),
    Row(79, "review union", 1, **_RD),
    Row(80, "review union", 2, **_W, **_HUMAN),
    Row(81, "review agenda", 2, **_UNFILED),
    Row(82, "review agenda", 2, _when(baseline=True), flags=("--baseline",), **_DD),
    Row(83, "review agenda", 4, _when(accept=True), flags=("--accept",), **_HUMAN),
    Row(84, "review digest", 2, **_UNFILED),
    Row(85, "review digest", 2, _when(baseline=True), flags=("--baseline",), **_DD),
    Row(86, "enrich", 3),
    Row(87, "init", "X"),
    Row(88, "init", "X", _when(dry_run=True)),
    Row(89, "doctor", 1, **_RD),
    Row(90, "install", "X"),
    # The read is the flag: the base row is `--check`'s, and the guard
    # refuses the bare write.
    Row(91, "figure sync", 4, _when(check=False), **_DF),
    Row(92, "figure sync", 1, **_RD),
    Row(93, "figure new", 4, **_DF),
    Row(94, "figure look", 2, **_DF),
    Row(95, "figure look", 2, _when(draft=True), flags=("--draft",), **_DF),
    Row(96, "figure check", 1, **_RD),
    Row(97, "webapp", "X"),
    # The `outline.md` generator (#1272): the outline holds the person's picks.
    Row(98, "draft dossier skeleton", 4, refused=True),
    # `--check` is a read, as outline's is: `--from` is the write.
    Row(99, "draft dossier style", 1, **_RD),
    Row(100, "draft dossier style", 4, _when(from_spec=True), flags=("--from",), **_DD),
    Row(101, "draft style-notes write", 4),
    Row(102, "draft style-notes show", 1, **_RD),
    # `--style-from` can fill `scope.md`'s `language:`, which set-language asks for every time.
    Row(103, "draft dossier init", 4, _when(style_from=True), flags=("--style-from",), **_HUMAN),
    Row(104, "draft paper", 1, **_RD),
    # A person approves each pick, and an agent's pick where no outline exists is refused.
    Row(105, "draft dossier pick", 1, **_RD),
    Row(106, "draft dossier pick", 4, _when(apply=True), flags=("--apply",), **_HUMAN),
    Row(107, "draft dossier discover", 1, **_RD),
    Row(108, "review activity", 1, **_RD),
    Row(109, "draft tokens mark", 4, **_DD),
    Row(110, "draft tokens show", 1, **_RD),
    Row(111, "draft dossier rollback", 1, **_RD),
    Row(112, "draft dossier rollback", 4, _when(force=True), flags=("--force",), **_HUMAN),
    # `--title` writes a new draft file, which a person approves every time.
    Row(113, "draft dossier init", 4, _when(title=True), flags=("--title",), **_HUMAN),
    # `--style-like` can fill `scope.md`'s `language:`, as `--style-from` does.
    Row(114, "draft dossier init", 4, _when(style_like=True), flags=("--style-like",), **_HUMAN),
    Row(115, "draft style fix", 4, **_DD),
    Row(116, "draft style dismiss", 4, **_DD),
    Row(117, "draft style restore", 4, **_DD),
    # A carry writes two drafts and one grant binds one, so only a person applies one.
    Row(118, "draft carry", 1, **_RD),
    Row(119, "draft carry", 4, _when(apply=True), flags=("--apply",), **_HUMAN),
    Row(120, "draft carry", 4, _when(apply=True, move=True), flags=("--apply", "--move"), **_HUMAN),
    Row(121, "review retention", 1, **_RD),
    Row(122, "review retention", 2, **_W, **_HUMAN),
    Row(123, "review agenda", 4, _when(unaccept=True), flags=("--unaccept",), **_HUMAN),
    Row(124, "review sources", 1, **_RD),
    Row(125, "review candidates", 1, **_RD),
    Row(126, "review coverage", 4, _when(reject=True), flags=("--reject",), **_HUMAN),
    Row(127, "review coverage", 4, _when(unreject=True), flags=("--unreject",), **_HUMAN),
)

_FORMATS_ONLY = "agenda digest figure provenance quotation retention support union".split()

# Per registered verb, the options that select no row: they change what is
# printed, or where a row's write lands, never whether it writes.
DISPLAY: dict[str, frozenset[str]] = {
    verb: frozenset(names.split())
    for verb, names in {
        "corpus discover": "paper why groups compare hops clusters inflation path family k origins",
        "corpus ledger": "list_all status citekey collection collections find field author sort"
        " desc grouped limit",
        "corpus topics": "topic",
        "draft carry": "section blocks after before end on_clash on_ref on_left_ref"
        " on_duplicate_figure on_math_conflict refs",
        "draft diff": "against",
        "draft dossier brief": "section check",
        "draft dossier check-evidence": "score",
        "review activity": "since draft stale limit",
        "draft dossier discover": "paper title draft contested topic topics verdict group_by limit",
        "draft dossier export": "out with_rendered",
        "draft dossier init": "genre figure_conventions topic prepare",
        "draft dossier mark-revision": "label",
        "draft dossier outline": "check",
        "draft dossier pick": "heading citekey passage digest",
        "draft dossier prune": "citekeys",
        "draft dossier sections": "citekeys",
        "draft dossier snapshot": "label",
        "draft dossier status": "all_dossiers steps",
        "draft dossier versions": "show_all",
        "draft dossier style": "check",
        "draft evidence": "output_format output_dir",
        "draft figures": "draft section",
        "draft paper": "passage context",
        "draft references": "heading",
        "draft registry index": "idx",
        "draft render": "output_format documentclass fontsize papersize margin csl output_dir "
        "fragment index_terms omit_solutions collapse_citations",
        "draft retrieve evidence": "citekey chars windows origin",
        "draft retrieve search": "k chars unit collection y_prev origin section",
        "draft spec init": "title author",
        "draft spec seed": "genre",
        "draft spec show": "unit",
        "draft spec status": "pipeline all_books",
        "draft spec sign": "by",
        "draft style": "language dismissed",
        "draft style fix": "with_",
        "draft style dismiss": "reason",
        "draft tokens mark": "skill",
        "draft tokens show": "draft by",
        "draft unit accept": "sources",
        "draft unit contract": "sources",
        "enrich": "target stages for_draft",
        "figure check": "page width layout",
        "figure look": "output_dir",
        "figure new": "layout",
        **{f"review {leaf}": "formats" for leaf in _FORMATS_ONLY},
        "review coverage": "queries k formats section reason",
        "review provenance": "line formats recheck",
        "review synthesis": "unit formats",
        "review uncited": "genre formats",
        "review verbatim overlap": "n",
        "review verbatim recheck": "baseline",
        "review verbatim scan": "min_run gap limit formats",
    }.items()
}

# Rows 8 and 9 (`corpus discover --html` and `--app`) were removed with
# their flags, and the numbers are not reused.
BY_NUMBER: Mapping[int, Row] = MappingProxyType({row.number: row for row in ROWS})

ENTRIES: dict[tuple[str, ...], str] = {
    tuple(row.entry.split()): row.verb for row in ROWS if row.base and row.entry
}


def rows_of(verb: str) -> tuple[Row, ...]:
    return tuple(row for row in ROWS if row.verb == verb)


def base_row(verb: str) -> Row:
    return next(row for row in ROWS if row.verb == verb and row.base)


def holds(row: Row, arguments: Mapping[str, object]) -> bool:
    """Whether `row` applies to a builder bound with `arguments`."""
    for name, wanted in row.when.items():
        value = arguments.get(name)
        if (bool(value) != wanted) if isinstance(wanted, bool) else (value != wanted):
            return False
    return not row.when_any or any(arguments.get(name) for name in row.when_any)


def matching(verb: str, arguments: Mapping[str, object]) -> tuple[Row, ...]:
    return tuple(row for row in rows_of(verb) if holds(row, arguments))
