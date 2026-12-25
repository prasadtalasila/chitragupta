"""Notice that the draft moved: a text fingerprint beside `scope.md`'s corpus one, and the staleness
classes a changed one can mean.

Uses `chitragupta.core.draft.spec.digest` (text), not `dossier.digest` (an unordered citekey set
that a rewording would not move). Nothing in Python sees a skill's edits, so `draft-reviser` calls
`dossier stamp` after the gate passes; a forgotten stamp reads as a human edit, the safe direction.
The classes are gated on `changed`, or they would fire on nearly every legacy dossier.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.progname import prog_for
from chitragupta.core import results
from chitragupta.core._journal_steps import write_unchanged
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier import SCOPE_MD, dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._citekeys import citekeys_by_section, evidence_blocks
from chitragupta.core.draft.dossier._sections import sections
from chitragupta.core.draft.dossier._stage import (
    Stage,
    read_scope,
    results_left,
    stage_of,
    stamped_stage,
    with_stage,
)
from chitragupta.core.draft.render_output import _math, _math_findings, _math_symbols
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import NotFound

# Any other shape, or absence, means "no baseline", never an error.
_DRAFT_DIGEST_LINE = re.compile(r"^-\s*draft digest:[^\r\n]*", re.MULTILINE)

_DRAFT_DIGEST_VALUE = re.compile(r"`([0-9a-f]{12})`")


def recorded_draft_digest(dossier: Path) -> "str | None":
    """`None` when there is no baseline."""
    scope = dossier / SCOPE_MD
    if not scope.is_file():
        return None
    line = _DRAFT_DIGEST_LINE.search(scope.read_text(encoding="utf-8"))
    if not line:
        return None
    value = _DRAFT_DIGEST_VALUE.search(line.group(0))
    return value.group(1) if value else None


def stamp(draft: Path) -> Path:
    """Rewrites the line in place, or appends it for an older dossier, and moves the stage; nothing
    else changes. Raises with no dossier rather than writing a fingerprint nothing else describes.
    """
    # Deferred: `chitragupta.core.draft.spec` imports `chitragupta.core.draft.dossier._sections`.
    from chitragupta.core.draft.spec import digest as text_digest

    if not draft.is_file():
        raise FileNotFoundError(f"No draft at {draft}.")
    scope = dossier_dir(draft) / SCOPE_MD
    if not scope.is_file():
        raise FileNotFoundError(f"No scope.md at {scope} -- run `dossier init` before stamping.")
    written = draft.read_text(encoding="utf-8")
    line = f"- draft digest: `{text_digest(written)}`"
    kept = read_scope(scope.parent)
    text = with_stage(kept, stamped_stage(draft, written))
    if _DRAFT_DIGEST_LINE.search(text):
        text = _DRAFT_DIGEST_LINE.sub(lambda _match: line, text, count=1)
    else:
        ending = "\r\n" if "\r\n" in text else "\n"
        text = text.rstrip("\r\n") + ending + line + ending
    write_unchanged("The stamp", scope, kept.encode("utf-8"), text.encode("utf-8"))
    return scope


@dataclass
class Staleness:
    """The five list fields stay empty until `changed`."""

    recorded_digest: "str | None"
    current_digest: str
    missing_evidence: "list[str]" = field(default_factory=list)
    orphaned_evidence: "list[str]" = field(default_factory=list)
    new_headings: "list[str]" = field(default_factory=list)
    stale_section_rows: "list[str]" = field(default_factory=list)
    desynced_math: "list[str]" = field(default_factory=list)

    @property
    def changed(self) -> bool:
        return self.recorded_digest is not None and self.recorded_digest != self.current_digest


def _math_desync(draft: Path, text: str) -> "list[str]":
    """Orphans only: gaps are a hygiene finding, not evidence the draft moved. Selected on
    `MathFinding.kind`, not message wording.
    """
    mapping = _math.load_mapping(draft)
    mapping_file = _math.mapping_path(draft)
    has_mapping_file = mapping_file is not None and mapping_file.is_file()
    return [
        finding.message
        for finding in _math_findings.findings(
            text, mapping, has_mapping_file, glossary=_math_symbols.glossary_spans(draft)
        )
        if finding.kind == "orphan"
    ]


def staleness(draft: Path) -> Staleness:
    from chitragupta.core.draft.spec import digest as text_digest  # see stamp()'s comment

    target = dossier_dir(draft)
    text = draft.read_text(encoding="utf-8")
    report = Staleness(recorded_draft_digest(target), text_digest(text))
    if not report.changed:
        return report

    cited = {key for _, key in citation_gate.extract_citekeys_for(draft, text)}
    recorded_evidence = set(evidence_blocks(target))
    report.missing_evidence = sorted(cited - recorded_evidence)
    report.orphaned_evidence = sorted(recorded_evidence - cited)

    headings = {section.title for section in sections(text)}
    recorded_sections = set(citekeys_by_section(target))
    report.new_headings = sorted(headings - recorded_sections)
    report.stale_section_rows = sorted(recorded_sections - headings)

    report.desynced_math = _math_desync(draft, text)
    return report


def recorded_but_uncited(draft: Path) -> "dict[str, list[str]]":
    """citekey -> which dossier files still record it. Deliberately ungated, unlike
    `Staleness.orphaned_evidence`, which needs a stamp. `rejected.md` is **not** read: a recorded
    rejection is not a defect.
    """
    target = dossier_dir(draft)
    text = draft.read_text(encoding="utf-8")
    cited = {key for _, key in citation_gate.extract_citekeys_for(draft, text)}
    surfaces = {
        "evidence": set(evidence_blocks(target)),
        "sections": {key for keys in citekeys_by_section(target).values() for key in keys},
    }
    found: dict[str, list[str]] = {}
    for surface, recorded in surfaces.items():
        for citekey in recorded - cited:
            found.setdefault(citekey, []).append(surface)
    return {citekey: sorted(names) for citekey, names in sorted(found.items())}


def status_lines(report: Staleness) -> "list[str]":
    lines = ["Draft fingerprint:"]
    if report.recorded_digest is None:
        lines.append("  not recorded -- run `dossier stamp` once the draft is ready.")
        return lines
    if not report.changed:
        lines.append(f"  unchanged since last stamp (digest `{report.recorded_digest}`).")
        return lines
    lines.append(
        f"  CHANGED since last stamp (was `{report.recorded_digest}`, "
        f"now `{report.current_digest}`)."
    )
    for key in report.missing_evidence:
        lines.append(f"    `{key}` is cited but has no evidence.md block")
    for key in report.orphaned_evidence:
        lines.append(f"    `{key}` has an evidence.md block but is no longer cited")
    for title in report.new_headings:
        lines.append(f'    "{title}" is a heading with no row in sections.md')
    for title in report.stale_section_rows:
        lines.append(f'    "{title}" has a sections.md row but no matching heading')
    lines.extend(f"    {warning}" for warning in report.desynced_math)
    return lines


class DossierStampPayload(Envelope, results.Noted):
    draft: str
    digest: "str | None"
    stage: Stage | None
    # The lines of the thesis author's own `Your result:` markers, which a stamp allows.
    results_left: list[int]
    said: str


STAMP = Invocation("draft dossier stamp", Positional("draft", kind="path"))


@results.command(STAMP)
def build_dossier_stamp(draft: str) -> DossierStampPayload:
    path = Path(draft)
    if not path.is_file():
        raise NotFound(f"No such draft: {draft}")
    try:
        stamp(path)
    except FileNotFoundError as exc:
        raise NotFound(
            f"No dossier at {draft_relpath(dossier_dir(path))}. Create one with "
            f"`{prog_for('draft')} dossier init {draft} --genre <genre>`."
        ) from exc
    target = dossier_dir(path)
    return DossierStampPayload(
        draft=draft_relpath(path),
        digest=recorded_draft_digest(target),
        stage=stage_of(target),
        results_left=results_left(path, path.read_text(encoding="utf-8")),
        said="Stamped. The agent's next revision starts from this text and corpus.",
    )
