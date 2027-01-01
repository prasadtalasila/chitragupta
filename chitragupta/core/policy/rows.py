"""The tier table as data: one row per command, and one per mode a flag selects that changes what
the command writes.
"""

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
    # A conversation that may only read files this one, for a reading the webapp follows.
    filed_under_read: bool = False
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
_MARKS, _MARK_FLAGS = ("knows", "forgets"), ("--knows", "--forgets")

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
    # The outline holds the person's picks.
    Row(98, "draft dossier skeleton", 4, refused=True),
    Row(99, "draft dossier style", 1, **_RD),
    Row(100, "draft dossier style", 4, _when(from_spec=True), flags=("--from",), **_DD),
    Row(101, "draft style-notes write", 4),
    Row(102, "draft style-notes show", 1, **_RD),
    # `--style-from` can fill `scope.md`'s `language:`, which set-language asks for every time.
    Row(103, "draft dossier init", 4, _when(style_from=True), flags=("--style-from",), **_HUMAN),
    Row(104, "draft paper", 1, **_RD),
    # A person approves each pick.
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
    Row(121, "review authorship", 1, **_RD),
    Row(122, "review authorship", 2, **_W, **_HUMAN),
    Row(123, "review agenda", 4, _when(unaccept=True), flags=("--unaccept",), **_HUMAN),
    Row(124, "review sources", 1, **_RD),
    Row(125, "review candidates", 1, **_RD),
    Row(126, "review coverage", 4, _when(reject=True), flags=("--reject",), **_HUMAN),
    Row(127, "review coverage", 4, _when(unreject=True), flags=("--unreject",), **_HUMAN),
    Row(128, "review uncited-cards", 1, **_RD),
    # `--add-to-spec` also edits the book's outline, which a person alone applies.
    Row(
        129,
        "draft carry",
        4,
        _when(apply=True, add_to_spec=True),
        flags=("--apply", "--add-to-spec"),
        **_HUMAN,
    ),
    # The outline is what a person signs.
    Row(130, "draft spec write", 4, **_HUMAN),
    # An agent accepts one unit at a time, with its own card.
    Row(131, "draft unit accept-many", 4, refused=True),
    # Regenerable outputs only, but minutes of toolchain, so an agent is asked.
    Row(132, "draft book assemble", 2, **_HUMAN),
    Row(133, "draft book status", 1, **_RD),
    Row(134, "corpus citations", 1, **_RD),
    Row(135, "review verbatim-cards", 1, **_RD),
    # It deletes the handoff it reads, and writes nothing.
    Row(136, "review feedback", 4, **_DD),
    # Who wrote the text is a claim only a person can make.
    Row(137, "draft dossier declare-author", 4, refused=True),
    Row(138, "draft query run", 1, **_RD),
    # A saved query is a person's own note, so an agent keeps one only when they say so.
    Row(139, "draft query run", 4, _when(save=True), flags=("--save",), **_HUMAN),
    Row(140, "draft query list", 1, **_RD),
    Row(141, "draft query show", 1, **_RD),
    Row(142, "draft query summary", 4, **_HUMAN),
    Row(143, "draft query delete", 4, **_HUMAN),
    Row(144, "draft query send", 1, **_RD),
    # The outline holds the person's own choices, so every send is theirs to allow.
    Row(145, "draft query send", 4, _when(apply=True), flags=("--apply",), **_HUMAN),
    Row(146, "draft actions list", 1, **_RD),
    # The actions are the project's, not a draft's, so a person decides each change.
    Row(147, "draft actions save", 4, **_HUMAN),
    Row(148, "draft actions delete", 4, **_HUMAN),
    Row(149, "draft preferences list", 1, **_RD),
    # Each one is the person's own answer.
    Row(150, "draft preferences accept", 4, **_HUMAN),
    Row(151, "draft preferences decline", 4, **_HUMAN),
    Row(152, "draft preferences remove", 4, **_HUMAN),
    Row(153, "draft dossier points", 1, **_RD),
    # Bookkeeping in the dossier, as `stamp` is: the agent records what the author answered.
    Row(154, "draft dossier points", 4, _when(settle=True), flags=("--settle",), **_DD),
    Row(155, "draft dossier stage", 4, **_DD),
    Row(156, "draft dossier init", 4, _when(skeleton=True), flags=("--skeleton",), **_DD),
    Row(157, "draft dossier rename-heading", 1, **_RD),
    # The outline holds the person's own choices, so each change to it is theirs to allow.
    Row(158, "draft dossier rename-heading", 4, _when(apply=True), flags=("--apply",), **_HUMAN),
    Row(159, "draft dossier drop-pick", 1, **_RD),
    Row(160, "draft dossier drop-pick", 4, _when(apply=True), flags=("--apply",), **_HUMAN),
    Row(161, "draft dossier backups", 1, **_RD),
    Row(162, "review results", 1, **_RD),
    Row(163, "figure list", 1, **_RD),
    Row(164, "draft dossier upkeep", 1, **_RD),
    Row(165, "corpus pdf", 1, **_RD),
    Row(166, "config list", 1, **_RD),
    Row(167, "config get", 1, **_RD),
    # An agent never changes the configuration its own guard is read from.
    Row(168, "config set", "X", refused=True),
    Row(169, "config wizard", "X", refused=True),
    Row(170, "profile card list", 1, **_RD),
    Row(171, "profile card show", 1, **_RD),
    Row(172, "profile card check", 1, **_RD),
    Row(173, "profile card copy", 4, **_HUMAN),
    Row(174, "profile card delete", 4, **_HUMAN),
    # Its report leaves the draft alone, so a reading need not take the draft from the person.
    Row(175, "review reader", 2, filed_under_read=True, **_UNFILED),
    # What the draft's reader knows is the person's to say.
    Row(176, "review reader", 4, when_any=_MARKS, flags=_MARK_FLAGS, **_HUMAN),
    Row(177, "draft dossier set-card", 4, **_HUMAN),
)

# Rows 8 and 9 were removed; the numbers are not reused.
BY_NUMBER: Mapping[int, Row] = MappingProxyType({row.number: row for row in ROWS})

ENTRIES: dict[tuple[str, ...], str] = {
    tuple(row.entry.split()): row.verb for row in ROWS if row.base and row.entry
}


def rows_of(verb: str) -> tuple[Row, ...]:
    return tuple(row for row in ROWS if row.verb == verb)


def base_row(verb: str) -> Row:
    return next(row for row in ROWS if row.verb == verb and row.base)


def holds(row: Row, arguments: Mapping[str, object]) -> bool:
    for name, wanted in row.when.items():
        value = arguments.get(name)
        if (bool(value) != wanted) if isinstance(wanted, bool) else (value != wanted):
            return False
    return not row.when_any or any(arguments.get(name) for name in row.when_any)


def matching(verb: str, arguments: Mapping[str, object]) -> tuple[Row, ...]:
    return tuple(row for row in rows_of(verb) if holds(row, arguments))
