"""`dossier init`, `mark-revision`, `stamp` and `set-language`'s text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_lines import Line, out, stdout_of
from chitragupta.core.draft.dossier._init_style import DossierInitPayload
from chitragupta.core.draft.dossier._draft_fingerprint import DossierStampPayload
from chitragupta.core.draft.dossier._language import DossierSetLanguagePayload
from chitragupta.core.draft.dossier._retrieval import DossierMarkRevisionPayload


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


def render_init(payload: DossierInitPayload) -> str:
    return stdout_of(init_lines(payload))


def mark_revision_lines(payload: DossierMarkRevisionPayload) -> Iterator[Line]:
    label = f" ({payload['label']!r})" if payload["label"] else ""
    yield out(f"Marked a revision boundary in {payload['path']}{label}.\n")


def render_mark_revision(payload: DossierMarkRevisionPayload) -> str:
    return stdout_of(mark_revision_lines(payload))


def stamp_lines(payload: DossierStampPayload) -> Iterator[Line]:
    yield out(f"{payload['draft']}: stamped at digest `{payload['digest']}`\n")
    yield out(f"  stage: {payload['stage']}\n")
    if payload["results_left"]:
        lines = ", ".join(map(str, payload["results_left"]))
        yield out(f"  your own results are still to write, on line {lines}\n")


def render_stamp(payload: DossierStampPayload) -> str:
    return stdout_of(stamp_lines(payload))


def set_language_lines(payload: DossierSetLanguagePayload) -> Iterator[Line]:
    yield out(f"  language: {payload['language']}  ->  {payload['scope']}\n")


def render_set_language(payload: DossierSetLanguagePayload) -> str:
    return stdout_of(set_language_lines(payload))
