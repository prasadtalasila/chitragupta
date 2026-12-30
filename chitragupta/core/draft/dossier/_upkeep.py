"""`dossier upkeep`: the state of the jobs that keep a dossier in step with its draft and the
corpus, in a sentence each. It writes nothing; each job's own command does.
"""

from collections.abc import Callable
from pathlib import Path
from typing import TypedDict

from chitragupta.core import results
from chitragupta.core.draft.dossier_files import (
    DossierError,
    digest,
    dossier_dir,
    draft_relpath,
    known_citekeys,
)
from chitragupta.core.draft.scope_md import recorded_corpus
from chitragupta.core.draft.dossier._acronyms import no_file, suggest_acronyms
from chitragupta.core.draft.dossier._citekeys import duplicate_evidence_keys, evidence_blocks
from chitragupta.core.draft.dossier._drift import DriftEntry, drift, is_clean
from chitragupta.core.draft.dossier._evidence_check import repeated_fields, reworded_claims
from chitragupta.core.draft.dossier._prune import WOULD_REMOVE, prune_evidence
from chitragupta.core.draft.dossier._renames import planned
from chitragupta.core.draft.dossier._upkeep_words import (
    NO_FILE,
    acronyms_said,
    prunable,
    renamable,
)
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.progname import prog_for
from chitragupta.core.refusals import NotFound, UsageRefused
from chitragupta.core.wording import counted

_RELIES, _GONE = "the draft relies on", "not in the corpus"
_NO_CORPUS = "There is no corpus to compare with. Sync it first."


class UpkeepJob(TypedDict):
    job: str
    said: str
    # Whether there is anything to look at or to do.
    found: bool
    # Whether asking for this job alone gives lines, which may be there with nothing to do.
    more: bool
    # What was found, one sentence each; empty unless this job was asked for.
    lines: list[str]
    # Why its write cannot run on this machine.
    blocked: str | None


class DossierUpkeepPayload(Envelope, results.Noted):
    draft: str
    jobs: list[UpkeepJob]


def _entry(said: str, lines: list[str], found: bool, blocked: str | None = None) -> UpkeepJob:
    return UpkeepJob(job="", said=said, found=found, more=bool(lines), lines=lines, blocked=blocked)


def _corpus_moved(dossier: Path, known: set[str]) -> UpkeepJob:
    """Set against set: the searches, which take seconds, run only when this job is asked for."""
    recorded = recorded_corpus(dossier)
    if recorded is None:
        said = "The dossier does not record which corpus the draft was written from."
        return _entry(said, [], False)
    if recorded[1] == digest(known):
        return _entry("The corpus has not changed since the dossier recorded it.", [], False)
    then, now = counted(recorded[0], "paper"), len(known)
    since = "The corpus has changed since the dossier recorded it"
    return _entry(f"{since}: {then} then, {now} now.", [], True)


def _missing(citekey: str, sections: list[str]) -> str:
    where = f" It is in: {', '.join(sections)}." if sections else ""
    return f"{citekey} is not in the corpus.{where}"


def _titled(each: dict) -> str:
    return f"{each['citekey']}, {each['title']}," if each["title"] else each["citekey"]


def _changes(report: DriftEntry) -> list[str]:
    return [
        *(_missing(key, sections) for key, sections in report["missing"].items()),
        *(f"{old} is now {to['new']}." for old, to in report["renamed"].items()),
        *(
            f"The collection {name} is gone, and the draft's searches name it."
            for name in report["unresolved_collections"]
        ),
        *(f"{_titled(e)} is found by: {'; '.join(e['queries'])}." for e in report["candidates"]),
        *(
            f"{_titled(e)} was rejected ({e['reason']}) and is still found by: "
            f"{'; '.join(e['queries'])}."
            for e in report["reconsider"]
        ),
    ]


def _changed(report: DriftEntry) -> str:
    missing, renamed = len(report["missing"]), len(report["renamed"])
    gone, new = len(report["unresolved_collections"]), len(report["candidates"])
    said = [
        (missing, f"paper {_RELIES} is {_GONE}", f"papers {_RELIES} are {_GONE}"),
        (renamed, "citekey was renamed", "citekeys were renamed"),
        (gone, "collection it searched is gone", "collections it searched are gone"),
    ]
    parts = [f"{n} {one if n == 1 else many}" for n, one, many in said if n]
    if new:
        parts.append(f"Its searches find {counted(new, 'new paper')}")
    return " ".join(f"{part}." for part in parts)


def _corpus(draft: Path, asked: bool) -> UpkeepJob:
    dossier, known = dossier_dir(draft), known_citekeys()
    if known is None:
        return _entry(_NO_CORPUS, [], False)
    if not asked:
        return _corpus_moved(dossier, known)
    report = drift(dossier).as_dict()
    if is_clean(report):
        said = "Every paper the draft relies on is in the corpus, and its searches find no new one."
        return _entry(said, _changes(report), False)
    return _entry(_changed(report), _changes(report), True)


def _renames(draft: Path, _: bool) -> UpkeepJob:
    if known_citekeys() is None:
        return _entry(_NO_CORPUS, [], False)
    try:
        plan, refused = planned(draft)
    except DossierError as exc:
        return _entry(f"{exc}.", [], False)
    lines = [
        f"{old} becomes {new}." + ("" if same else " Its PDF changed, so check its quotes after.")
        for old, new, same in plan
    ]
    lines += [f"{reason}." for reason in refused.values()]
    return _entry(renamable(len(plan), len(refused)), lines, bool(plan))


def _unused(draft: Path, _: bool) -> UpkeepJob:
    outcomes = prune_evidence(draft, None, False)
    gone = [key for key, outcome in outcomes.items() if outcome == WOULD_REMOVE]
    lines = [f"The draft does not cite {key}." for key in gone]
    lines += [f"{key}: {said}." for key, said in outcomes.items() if key not in gone]
    return _entry(prunable(len(gone), len(outcomes) - len(gone)), lines, bool(gone))


def _unread(dossier: Path) -> list[str]:
    blocks = [
        f"{key} has {count} blocks, and only the first is read. Merge them."
        for key, count in duplicate_evidence_keys(dossier).items()
    ]
    fields = [
        f"{key} has {count} {name}: lines, and only the first is read. Merge them."
        for key, block in evidence_blocks(dossier).items()
        for name, count in repeated_fields(block).items()
    ]
    return blocks + fields


def _wording(draft: Path, _: bool) -> UpkeepJob:
    dossier = dossier_dir(draft)
    unread = _unread(dossier)
    alike = [
        f"{key}: the claim reads like its quote{f' {index} of {of}' if of > 1 else ''}. Read "
        "again whether it is your own reading."
        for key, hits in reworded_claims(dossier).items()
        for index, of, _score in hits
    ]
    count = len(alike)
    said = "No claim reads like its quote."
    if count:
        said = f"{counted(count, 'claim')} {'reads like its' if count == 1 else 'read like their'} "
        said += "quote." if count == 1 else "quotes."
    if unread:
        said += f" {counted(len(unread), 'thing')} in evidence.md "
        said += "is never read." if len(unread) == 1 else "are never read."
    return _entry(said, unread + alike, bool(unread or alike))


def _acronyms(draft: Path, _: bool) -> UpkeepJob:
    found = suggest_acronyms(draft)
    lines = [f"{acronym}: {expansion}" for acronym, expansion in sorted(found.items())]
    blocked = NO_FILE if no_file() else None
    return _entry(acronyms_said(len(found), added=False), lines, bool(found), blocked)


JOBS: dict[str, Callable[[Path, bool], UpkeepJob]] = {
    "corpus": _corpus,
    "renames": _renames,
    "unused": _unused,
    "wording": _wording,
    "acronyms": _acronyms,
}

UPKEEP = Invocation(
    "draft dossier upkeep", Positional("draft", kind="path"), Option("job", "--job")
)


@results.command(UPKEEP)
def build_dossier_upkeep(draft: str, *, job: str | None = None) -> DossierUpkeepPayload:
    """Every job's state from cheap reads, or one job's in full."""
    path = Path(draft)
    if not path.is_file():
        raise NotFound(f"No such draft: {draft}")
    if job is not None and job not in JOBS:
        raise UsageRefused(f"No job called {job}; the jobs are {', '.join(JOBS)}.")
    dossier = dossier_dir(path)
    if not dossier.is_dir():
        raise NotFound(
            f"No dossier at {draft_relpath(dossier)}. Create one with "
            f"`{prog_for('draft')} dossier init {draft} --genre <genre>`."
        )
    found = [
        {**JOBS[name](path, job is not None), "job": name}
        for name in ([job] if job is not None else JOBS)
    ]
    return DossierUpkeepPayload(
        draft=draft_relpath(path),
        jobs=[UpkeepJob(**(each if job is not None else {**each, "lines": []})) for each in found],
    )
