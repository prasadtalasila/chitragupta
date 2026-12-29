"""`dossier check-evidence` and `acronyms-suggest`'s text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_command import BARE, Command, ERROR
from chitragupta.cli.draft._dossier_lines import Line, out
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier._acronyms import (
    DossierAcronymsSuggestPayload,
    build_dossier_acronyms_suggest,
)
from chitragupta.core.draft.dossier._evidence_check import (
    DossierCheckEvidencePayload,
    build_dossier_check_evidence,
)
from chitragupta.core.refusals import NotFound


def check_evidence_lines(payload: DossierCheckEvidencePayload) -> Iterator[Line]:
    # First: a duplicated heading means findings below may be about text not in play.
    for entry in payload["duplicates"]:
        yield out(
            f"[warn] {entry['citekey']}: {entry['count']} blocks under one citekey -- the first "
            "is the one every reader gets. Merge them, or the later ones are text "
            "nothing will ever read.\n"
        )
    # A repeated `claim:` means only the first was compared, so the clean
    # line below would claim more than was checked.
    for entry in payload["repeated"]:
        yield out(
            f"[warn] {entry['citekey']}: {entry['count']} {entry['field']}: lines -- "
            "only the first is read. Merge them.\n"
        )
    if not payload["findings"] and not payload["repeated"]:
        yield out("No claim: reads like its quote: reworded.\n")
    for finding in payload["findings"]:
        which = f"quote {finding['index']} of {finding['of']}" if finding["of"] > 1 else "quote:"
        yield out(
            f"[warn] {finding['citekey']}: claim: reads like {which} with its words moved -- "
            "re-read whether this is your own reading of the source, not a cue "
            "to reword until this warning goes away.\n"
        )
        if payload["score"]:
            yield out(f"    ({finding['score']:.0%} content-word bigram overlap with {which})\n")


_CASE_REMINDER = (
    "\n  Case is authoritative: write a common noun in lower case (WRITING-STANDARDS.md §9).\n"
)


def acronyms_suggest_lines(payload: DossierAcronymsSuggestPayload) -> Iterator[Line]:
    found = payload["acronyms"]
    if payload["refused"] is not None:
        yield out(f"  {payload['refused']}\n")
        return
    if not found:
        yield out("  No new acronyms to suggest.\n")
        return
    if payload["apply"]:
        yield out(
            f"  Wrote {len(found)} new entr{'y' if len(found) == 1 else 'ies'} "
            f"to {payload['path']}:\n\n"
        )
    else:
        yield out(
            "  New acronyms in this draft's glossary or its own prose, not "
            "yet in your vocabulary. Nothing is written -- re-run with "
            "--apply to add them to your own [style].acronyms file:\n\n"
        )
    for term, definition in sorted(found.items()):
        yield out(f'  {term} = "{definition}"\n')
    yield out(_CASE_REMINDER)


COMMANDS = {
    "acronyms-suggest": Command(
        build_dossier_acronyms_suggest,
        lambda a: build_dossier_acronyms_suggest(a.draft, apply=a.apply),
        acronyms_suggest_lines,
        {NotFound: BARE, DossierError: ERROR},
    ),
    "check-evidence": Command(
        build_dossier_check_evidence,
        lambda a: build_dossier_check_evidence(a.draft, score=a.score),
        check_evidence_lines,
        {NotFound: ("", "stdout"), DossierError: ERROR},
    ),
}
