"""`dossier status --steps`: a draft's genre steps, each task's state read
from the dossier, the draft, the gate and the filed agenda.

Never imports `core/review/`: the agenda path is the review mirror's
arithmetic, pinned to `review.report_path` by a test.
"""

import json
import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core import config, events
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier import EVIDENCE_MD, SCOPE_MD, SECTIONS_MD, draft_relpath
from chitragupta.core.draft.dossier import recorded_genre
from chitragupta.core.draft.draft_title import draft_title
from chitragupta.core.draft.dossier._outline import Outline, declares_something
from chitragupta.core.draft.dossier._scope_read import filled_fields
from chitragupta.core.draft.dossier._status import Status, status
from chitragupta.core.draft.dossier._status_entries import (
    AgendaEntry,
    AgendaItemEntry,
    StageState,
    StepsEntry,
    StepStage,
    StepTask,
    TaskState,
)
from chitragupta.core.draft.dossier._steps_table import STAGES, TABLES, Rule, TaskSpec
from chitragupta.core.draft.style_language import language_of
from chitragupta.core.ledger_citable import citable_citekeys, unparsed_citekeys

UNRECORDED = "Not recorded by any file."


@dataclass
class _Facts:
    report: Status
    draft: Path
    gate: citation_gate.GateFile | None
    gate_problem: str | None
    agenda: AgendaEntry | None

    def entries(self, name: str) -> int:
        return next((f.entries for f in self.report.files if f.name == name and f.present), 0)

    def scope_filled(self) -> set[str]:
        text = (self.report.dossier / SCOPE_MD).read_text(encoding="utf-8")
        return filled_fields(text, self.draft)


def agenda_path(draft: Path) -> Path:
    mirrored = config.mirrored_dir(draft, config.DRAFTS_DIR, config.REVIEW_DIR)
    return (mirrored or config.REVIEW_DIR) / f"{Path(draft).stem}.agenda.json"


def _local_time(seconds: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(seconds))


def _items(document: object) -> list[AgendaItemEntry] | None:
    if not isinstance(document, dict) or document.get("aid") != "agenda":
        return None
    items = document.get("items")
    keys = AgendaItemEntry.__annotations__
    if not isinstance(items, list) or not all(
        isinstance(item, dict) and set(keys) <= set(item) for item in items
    ):
        return None
    return [AgendaItemEntry(**{key: item[key] for key in keys}) for item in items]


def _agenda(draft: Path) -> AgendaEntry | None:
    path = agenda_path(draft)
    if not path.is_file():
        return None
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        document = None
    items = _items(document)
    if items is None:
        events.note(f"{draft_relpath(path)} is not an agenda payload; the agenda is left out.")
        return None
    filed = path.stat().st_mtime
    return AgendaEntry(
        path=draft_relpath(path),
        filed_at=_local_time(filed),
        older_than_draft=draft.is_file() and draft.stat().st_mtime > filed,
        items=items,
    )


def _gate(draft: Path | None) -> tuple[citation_gate.GateFile | None, str | None]:
    if draft is None:
        return None, None
    try:
        with ledger.reading() as con:
            known, unparsed = citable_citekeys(con), unparsed_citekeys(con)
    except (ledger.NoLedger, ledger.StaleLedger, ledger.UnreadableLedger, sqlite3.Error) as exc:
        return None, " ".join(str(exc).split())
    checked = citation_gate.check_document(draft, known, unparsed)
    return citation_gate.file_result(draft_relpath(draft), checked), None


def _plural(count: int, one: str, many: str) -> str:
    return f"{count} {one if count == 1 else many}"


def _language(facts: _Facts) -> tuple[TaskState, str]:
    tag = language_of(facts.draft)
    return ("done", f"The language is {tag}.") if tag else ("pending", "No language recorded.")


def _reader(facts: _Facts) -> tuple[TaskState, str]:
    if {"reader", "covers"} <= facts.scope_filled():
        return "done", "scope.md names the reader and what it covers."
    return "pending", "scope.md lacks the reader or what it covers."


def _retrieved(facts: _Facts) -> tuple[TaskState, str]:
    calls = facts.report.retrieval_calls
    if calls:
        return "done", f"{_plural(calls, 'retrieval call', 'retrieval calls')} logged."
    return "pending", "No retrieval logged."


def _scored(facts: _Facts) -> tuple[TaskState, str]:
    blocks = facts.entries(EVIDENCE_MD)
    if blocks:
        return "done", f"evidence.md holds {_plural(blocks, 'block', 'blocks')}."
    return "pending", "evidence.md holds no block."


def _used_outline(facts: _Facts) -> tuple[Outline | None, str]:
    declared = facts.report.declared
    if declared is None:
        return None, "No outline.md."
    if not declared.sections:
        return None, "outline.md declares no section."
    return declared, ""


def _outline(facts: _Facts) -> tuple[TaskState, str]:
    declared, unused = _used_outline(facts)
    if declared is None:
        return "not_used", unused
    drift = facts.report.declared_vs_actual
    not_run = sum(len(section.not_run) for section in drift.sections.values())
    if not not_run:
        return "done", "Every declared query has run."
    return "pending", f"{_plural(not_run, 'declared query has', 'declared queries have')} not run."


def _covered(facts: _Facts) -> tuple[TaskState, str]:
    declared, unused = _used_outline(facts)
    if declared is None:
        return "not_used", unused
    written = {section.title for section in facts.report.outline}
    missing = [h for h in declared.sections if h not in written]
    if missing:
        return "pending", f"No draft heading for {missing[0]}."
    return "done", "The draft has a heading for every outline section."


def _drafted(facts: _Facts) -> tuple[TaskState, str]:
    if facts.report.draft is None:
        return "pending", "No draft yet."
    headings = len(facts.report.outline)
    if headings:
        return "done", f"The draft has {_plural(headings, 'heading', 'headings')}."
    return "pending", "The draft has no heading."


def _sections(facts: _Facts) -> tuple[TaskState, str]:
    rows = facts.entries(SECTIONS_MD)
    stale = facts.report.fingerprint.stale_section_rows if facts.report.fingerprint else []
    if not rows:
        return "pending", "sections.md has no row."
    if stale:
        return "pending", f"sections.md has a row for no heading: {', '.join(stale)}."
    return "done", f"sections.md has {_plural(rows, 'row', 'rows')}."


def _gate_task(facts: _Facts) -> tuple[TaskState, str]:
    if facts.gate_problem is not None:
        return "unknown", facts.gate_problem
    if facts.gate is None:
        return "pending", "No draft to gate."
    if facts.gate["ok"]:
        return (
            "done",
            f"The gate passes on {_plural(facts.gate['citations'], 'citation', 'citations')}.",
        )
    keys = ", ".join(dict.fromkeys(entry["citekey"] for entry in facts.gate["unknown"]))
    return "pending", f"The gate fails on {keys}."


def _agenda_task(facts: _Facts) -> tuple[TaskState, str]:
    if facts.agenda is None:
        return "not_used", "No agenda filed."
    items = len(facts.agenda["items"])
    return "done", f"Filed {facts.agenda['filed_at']} with {_plural(items, 'item', 'items')}."


def _references(facts: _Facts) -> tuple[TaskState, str]:
    if any(section.title.strip() == "References" for section in facts.report.outline):
        return "done", "The draft has a References heading."
    return "pending", "No References heading."


def _rendered(facts: _Facts) -> tuple[TaskState, str]:
    mirrored = config.mirrored_dir(facts.draft, config.DRAFTS_DIR, config.RENDERED_DIR)
    pdf = (mirrored or config.RENDERED_DIR) / f"{facts.draft.stem}.pdf"
    name = draft_relpath(pdf)
    if facts.report.draft is None or not pdf.is_file():
        return "pending", f"No {name}."
    made, edited = pdf.stat().st_mtime, facts.draft.stat().st_mtime
    times = f"({_local_time(made)}) is {{}} than the draft ({_local_time(edited)})"
    if made >= edited:
        return "done", f"{name} {times.format('newer')}."
    return "pending", f"{name} {times.format('older')}."


def _stamped(facts: _Facts) -> tuple[TaskState, str]:
    fingerprint = facts.report.fingerprint
    if fingerprint is None or fingerprint.recorded_digest is None:
        return "pending", "Never stamped."
    if fingerprint.changed:
        return "pending", "The draft changed after its stamp."
    return "done", "The stamp matches the draft."


_RULES: dict[Rule, Callable[[_Facts], tuple[TaskState, str]]] = {
    # A genre, and so a table, is only ever read from a present scope.md.
    "scope": lambda facts: ("done", "scope.md is present."),
    "reader": _reader,
    "language": _language,
    "retrieved": _retrieved,
    "scored": _scored,
    "outline": _outline,
    "covered": _covered,
    "unrecorded": lambda facts: ("unrecorded", UNRECORDED),
    "drafted": _drafted,
    "sections": _sections,
    "gate": _gate_task,
    "agenda": _agenda_task,
    "references": _references,
    "rendered": _rendered,
    "stamped": _stamped,
}


def _task_state(rule: Rule, facts: _Facts) -> tuple[TaskState, str]:
    return _RULES[rule](facts)


def _task(spec: TaskSpec, facts: _Facts) -> StepTask:
    state, evidence = _task_state(spec.rule, facts)
    return StepTask(
        id=spec.id,
        label=spec.label,
        state=state,
        commands=list(spec.commands),
        skill_steps=list(spec.steps),
        evidence=evidence,
    )


# `unrecorded` never blocks: a stage of only it and `not_used` is unused.
def _own_state(tasks: list[StepTask]) -> StageState | None:
    found = {task["state"] for task in tasks}
    if found <= {"not_used", "unrecorded"}:
        return "not_used"
    if found <= {"done", "not_used", "unrecorded"}:
        return "done"
    return None


def _filled(stage_id: str, facts: _Facts) -> bool:
    declared = facts.report.declared
    if stage_id == "scope":
        return bool(facts.scope_filled())
    if stage_id == "outline":
        return bool(declared and any(map(declares_something, declared.sections.values())))
    if stage_id == "evidence":
        return bool(declared and any(s.picks for s in declared.sections.values()))
    return False


def _stages(table: tuple[TaskSpec, ...], facts: _Facts) -> list[StepStage]:
    stages, current = [], None
    for stage_id, label in STAGES:
        tasks = [_task(spec, facts) for spec in table if spec.stage == stage_id]
        state = _own_state(tasks)
        if state is None:
            state, current = ("pending", current) if current else ("current", stage_id)
        commands = list(dict.fromkeys(c for task in tasks for c in task["commands"]))
        findings = len(facts.agenda["items"]) if stage_id == "check" and facts.agenda else None
        stages.append(
            StepStage(
                id=stage_id,
                label=label,
                state=state,
                commands=commands,
                findings=findings,
                tasks=tasks,
                filled=_filled(stage_id, facts),
            )
        )
    return stages


def _reason(dossier: Path, genre: str | None) -> str | None:
    if not dossier.is_dir():
        return "No dossier for this draft."
    if genre is None:
        return "scope.md records no genre, so this draft's steps are not known."
    if genre not in TABLES:
        return f"The {genre} genre has no writer skill, so it has no steps to show."
    return None


def steps_entry(draft_or_dossier: Path) -> StepsEntry:
    report = status(draft_or_dossier)
    draft = report.draft or Path(draft_or_dossier)
    gate, gate_problem = _gate(report.draft)
    facts = _Facts(report, draft, gate, gate_problem, _agenda(draft))
    genre = recorded_genre(report.dossier)
    reason = _reason(report.dossier, genre)
    stages = [] if reason else _stages(TABLES[genre], facts)
    return StepsEntry(
        draft=draft_relpath(report.draft) if report.draft else None,
        title=draft_title(report.draft) if report.draft else None,
        dossier=draft_relpath(report.dossier),
        genre=genre,
        known=reason is None,
        reason=reason,
        dossier_missing=not report.dossier.is_dir(),
        stages=stages,
        current=next((s["id"] for s in stages if s["state"] == "current"), None),
        drifted=report.drifted,
        gate=gate,
        gate_problem=gate_problem,
        agenda=facts.agenda,
    )
