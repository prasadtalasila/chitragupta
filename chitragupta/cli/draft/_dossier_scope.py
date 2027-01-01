"""`dossier init`, `mark-revision`, `stamp`, `set-language` and `set-card`'s text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_command import Command, ERROR
from chitragupta.cli.draft._dossier_lines import Line, out
from chitragupta.core.draft.dossier import (
    DossierError,
    DossierSetCardPayload,
    build_dossier_set_card,
)
from chitragupta.core.draft.new_draft.command import DossierInitPayload, build_dossier_init
from chitragupta.core.draft.dossier._draft_fingerprint import (
    DossierStampPayload,
    build_dossier_stamp,
)
from chitragupta.core.draft.dossier._language import (
    DossierSetLanguagePayload,
    build_dossier_set_language,
)
from chitragupta.core.draft.dossier._retrieval import (
    DossierMarkRevisionPayload,
    build_dossier_mark_revision,
)
from chitragupta.core.refusals import Conflict, NotFound, Refusal, UsageRefused


def _planned(payload: DossierInitPayload) -> Iterator[Line]:
    if payload["stage"] == "skeleton-planned":
        yield out("  a skeleton is planned: `dossier stage` takes it once its points are written\n")


def init_lines(payload: DossierInitPayload) -> Iterator[Line]:
    if payload["draft_created"]:
        yield out(f"Created {payload['draft_created']}.\n")
    if not payload["created"] and not payload["style"]:
        yield out(f"Dossier already complete: {payload['dossier']}\n")
        yield from _planned(payload)
        return
    yield out(f"Dossier: {payload['dossier']}\n")
    for name in payload["created"]:
        yield out(f"  created {name}\n")
    if payload["style"] and "style.md" not in payload["created"]:
        yield out("  style.md already present, kept\n")
    if payload["style"]:
        yield out(f"  style learnt from {payload['style']}\n")
    if payload["language_set"]:
        yield out(f"  language set to {payload['language_set']}\n")
    yield from _planned(payload)
    if not payload["fingerprinted"]:
        yield out(f"\n  No ledger at {payload['ledger']}, so no corpus fingerprint was\n")
        yield out("  recorded. Drift checks will be unavailable for this dossier.\n")


def mark_revision_lines(payload: DossierMarkRevisionPayload) -> Iterator[Line]:
    label = f" ({payload['label']!r})" if payload["label"] else ""
    yield out(f"Marked a revision boundary in {payload['path']}{label}.\n")


def stamp_lines(payload: DossierStampPayload) -> Iterator[Line]:
    yield out(f"{payload['draft']}: stamped at digest `{payload['digest']}`\n")
    yield out(f"  stage: {payload['stage']}\n")
    if payload["results_left"]:
        lines = ", ".join(map(str, payload["results_left"]))
        yield out(f"  your own results are still to write, on line {lines}\n")


def set_language_lines(payload: DossierSetLanguagePayload) -> Iterator[Line]:
    yield out(f"  language: {payload['language']}  ->  {payload['scope']}\n")


def set_card_lines(payload: DossierSetCardPayload) -> Iterator[Line]:
    said = f"card: {payload['card']}" if payload["card"] else "no reader card"
    yield out(f"  {said}  ->  {payload['scope']}\n")


COMMANDS = {
    "init": Command(
        build_dossier_init,
        lambda a: build_dossier_init(
            a.draft,
            a.genre,
            outline=a.outline,
            style_from=a.style_from,
            figure_conventions=a.figure_conventions,
            title=a.title,
            topic=a.topic,
            prepare=a.prepare,
            style_like=a.style_like,
            skeleton=a.skeleton,
        ),
        init_lines,
        {DossierError: ERROR, UsageRefused: ERROR, Conflict: ERROR},
    ),
    "mark-revision": Command(
        build_dossier_mark_revision,
        lambda a: build_dossier_mark_revision(a.draft, a.label),
        mark_revision_lines,
        {DossierError: ERROR},
    ),
    "stamp": Command(
        build_dossier_stamp,
        lambda a: build_dossier_stamp(a.draft),
        stamp_lines,
        {NotFound: ("", "stdout"), DossierError: ERROR, Conflict: ERROR},
    ),
    "set-language": Command(
        build_dossier_set_language,
        lambda a: build_dossier_set_language(a.draft, a.language),
        set_language_lines,
        {DossierError: ERROR, Refusal: ("  ", "stderr")},
    ),
    "set-card": Command(
        build_dossier_set_card,
        lambda a: build_dossier_set_card(a.draft, a.name, none=a.none),
        set_card_lines,
        {DossierError: ERROR, Refusal: ("  ", "stderr")},
    ),
}
