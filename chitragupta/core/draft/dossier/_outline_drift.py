"""Did a draft follow its declared outline? `outline.md` against `retrieval.md`."""

from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.draft.dossier import OUTLINE_MD
from chitragupta.core.draft.dossier._outline import Outline, parse
from chitragupta.core.draft.dossier._retrieval import recorded_queries_with_evidence


@dataclass
class SectionDrift:
    """One `outline.md` section's declared queries, split by whether
    `retrieval.md` shows them actually run verbatim (`origin=declared`).

    `run_empty` is a **subset of `run`** (#480): issued, but every row
    returned nothing. `run` still means issued (#470).
    """

    heading: str
    run: list[str] = field(default_factory=list)
    not_run: list[str] = field(default_factory=list)
    run_empty: list[str] = field(default_factory=list)


@dataclass
class OutlineDrift:
    """ "Did this draft follow its declared outline?", read from
    `retrieval.md`'s `origin` column rather than trusted.

    `extended` is flat: `retrieval.md` records no section for a call.
    `regrounded` (E4's `--y-prev` rounds) is also counted in `run`, since
    the declared query did execute, and listed so `status` can say so.
    """

    sections: "dict[str, SectionDrift]" = field(default_factory=dict)
    extended: list[str] = field(default_factory=list)
    regrounded: list[str] = field(default_factory=list)


def _normalised(query: str) -> str:
    """Whitespace-collapsed as `log_retrieval` does, or differently spaced
    queries read as never run."""
    return " ".join(query.split())


def declared_vs_actual(dossier: Path, outline: "Outline | None" = None) -> OutlineDrift:
    """Compares `outline.md`'s declared queries against what
    `retrieval.md` actually shows ran, by whitespace-normalised text.

    With no `outline.md`, every section is empty: nothing to drift from.
    """
    if outline is None:
        path = dossier / OUTLINE_MD
        outline = parse(path.read_text(encoding="utf-8")) if path.is_file() else Outline()

    triples = recorded_queries_with_evidence(dossier)
    declared = [(q, e) for q, origin, e in triples if origin in ("declared", "reground")]
    run = {_normalised(q) for q, _ in declared}
    grounded = {_normalised(q) for q, evidence in declared if evidence}
    extended = [query for query, origin, _ in triples if origin == "extended"]
    regrounded = [query for query, origin, _ in triples if origin == "reground"]

    sections = {
        heading: SectionDrift(
            heading=heading,
            run=[q for q in section.queries if _normalised(q) in run],
            not_run=[q for q in section.queries if _normalised(q) not in run],
            run_empty=[q for q in section.queries if _normalised(q) in run - grounded],
        )
        for heading, section in outline.sections.items()
    }
    return OutlineDrift(sections=sections, extended=extended, regrounded=regrounded)
