"""`enrich`'s work: the selected stages over the ledger's corpus, as a payload. Each stage
self-probes and reports `ok`, `partial`, `skipped` or `error`; a stage that raises is an `error`,
never an abort.
"""

import json
import logging
from types import SimpleNamespace
from typing import Literal, TypedDict

from chitragupta.core import config, events, install, results, runlock
from chitragupta.core.corpus import logging_setup
from chitragupta.core.corpus.enrich import corpus
from chitragupta.core.corpus.enrich._stage_details import StageDetail
from chitragupta.core.corpus.enrich._docling_pool import StageProgress
from chitragupta.core.corpus.enrich._outcome import skipped
from chitragupta.core.corpus.enrich._scope import resolve_scope, scope_corpus
from chitragupta.core.corpus.enrich.embed_index import EmbedDone, EmbedReached
from chitragupta.core.corpus.enrich.stages import STAGE_FUNCS
from chitragupta.core.envelope import Envelope
from chitragupta.core.events import Interrupted, Notice, OnEvent, ignore
from chitragupta.core.invocation import Invocation, Option

# A fixed name, not __name__: docs/CONFIG.md tells readers to grep logs/pipeline.log for it.
logger = logging.getLogger("chitragupta.enrich")

STAGE_ORDER = [
    "docling",
    "embed",
    "bertopic",
    "extract-keywords",
    "seed-topics",
    "converge",
    "topic-graph",
]

ERROR = "error"

# What the stages import from the `enrich` extra. Any other missing module
# is a broken install, which stays an `error`.
_EXTRA_MODULES = frozenset(
    "bertopic chromadb hdbscan networkx numpy scipy sentence_transformers sklearn umap".split()
)


class StageStarted(TypedDict):
    kind: Literal["stage"]
    name: str


class StageOutcome(TypedDict):
    name: str
    status: Literal["ok", "partial", "skipped", "error"]
    detail: StageDetail


class StageResult(StageOutcome):
    kind: Literal["stage_result"]


EnrichEvent = (
    Notice | StageStarted | StageResult | StageProgress | EmbedReached | EmbedDone | Interrupted
)


class EnrichPayload(Envelope, results.Noted):
    target: str
    for_draft: str | None
    bib_file: str
    corpus: int
    enriched: int
    stages: list[StageOutcome]
    errored: list[str]


INVOCATION = Invocation(
    "enrich",
    Option("target", "--target", default="host"),
    Option("stages", "--stages"),
    Option("for_draft", "--for-draft", kind="path"),
    slow=True,
)


@results.command(INVOCATION, events=EnrichEvent)
def build_enrich(
    *,
    stages: str | None = None,
    for_draft: str | None = None,
    target: str = "host",
    on_event: OnEvent = ignore,
    configure_logging: bool = False,
) -> EnrichPayload:
    """Raises `ScopeRefused` (3) before the lock, `runlock.AlreadyRunning` (2), and
    `ledger.NoLedger` (1) or `ScopeRefused` inside it.
    """
    options = SimpleNamespace(target=target, stages=stages, for_draft=for_draft)
    with events.sink(on_event):
        selected = selected_stages(stages, for_draft)
        scope = resolve_scope(for_draft, selected) if for_draft else None
        # Same lock as sync: a sync re-parsing a document mid-run would hand this run two versions
        # of its .txt.
        with runlock.pipeline_lock():
            # Inside the lock: see logging_setup's module docstring.
            if configure_logging:
                logging_setup.configure()
            return _run(options, selected, scope)


def selected_stages(stages: str | None, for_draft: str | None) -> set[str]:
    """Unknown names are warned about, not filtered."""
    if stages is None:
        # Just docling with a scope: the other stages are refused with one.
        stages = "docling" if for_draft else ",".join(STAGE_ORDER)
    selected = {name.strip() for name in stages.split(",") if name.strip()}

    # An unrecognized name would otherwise be a silent no-op.
    unknown = sorted(selected - set(STAGE_ORDER))
    if unknown:
        # Not logged: no log file may be opened before the lock.
        events.report(
            f"WARNING: unknown stage(s) {', '.join(unknown)} -- "
            f"known stages: {', '.join(STAGE_ORDER)}"
        )
    return selected


def _run(options: SimpleNamespace, selected: set[str], scope: set[str] | None) -> EnrichPayload:
    docs = corpus.build_corpus()
    total = len(docs)
    logging_setup.say(logger, f"Target: {options.target}")
    if scope is None:
        logging_setup.say(logger, f"Corpus: {total} doc(s) from {config.BIB_FILE_PATH}")
    else:
        docs = scope_corpus(docs, scope, options.for_draft, selected)

    outcomes = [_run_stage(name, docs, options) for name in STAGE_ORDER if name in selected]
    payload = EnrichPayload(
        target=options.target,
        for_draft=options.for_draft,
        bib_file=str(config.BIB_FILE_PATH),
        corpus=total,
        enriched=len(docs),
        stages=outcomes,
        errored=[outcome["name"] for outcome in outcomes if outcome["status"] == ERROR],
    )
    _log_summary(payload)
    return payload


def _run_stage(name: str, docs: list, options: SimpleNamespace) -> StageOutcome:
    events.emit(StageStarted(kind="stage", name=name))
    logging_setup.log_only(logger, f"\n=== {name} ===")
    try:
        result = STAGE_FUNCS[name](docs, options)
    except ModuleNotFoundError as exc:
        result = _without_module(exc)
    except Exception as exc:  # noqa: BLE001 -- a stage failing must not abort the run
        result = {"status": ERROR, "detail": f"{type(exc).__name__}: {exc}"}
    outcome = StageOutcome(name=name, status=result["status"], detail=_jsonable(result["detail"]))
    events.emit(StageResult(kind="stage_result", **outcome))
    _log_result(outcome)
    return outcome


def _without_module(exc: ModuleNotFoundError) -> dict:
    if (exc.name or "").partition(".")[0] not in _EXTRA_MODULES:
        return {"status": ERROR, "detail": f"{type(exc).__name__}: {exc}"}
    reason = f"{exc.name} is not installed, so this stage cannot run -- {install.enrich_remedy()}"
    return skipped(reason)


def _jsonable(detail: object) -> StageDetail:
    # JSON values, so the rendered text is the same before and after a round trip.
    return detail if isinstance(detail, str) else json.loads(json.dumps(detail, default=str))


def _log_result(outcome: StageOutcome) -> None:
    """One line, since a multi-line record has only its first line timestamped. A failed stage logs
    at WARNING: the stage swallowed the exception, so this is its only trace.
    """
    detail = outcome["detail"]
    shown = detail if isinstance(detail, str) else json.dumps(detail, default=str)
    level = logging.WARNING if outcome["status"] == ERROR else logging.INFO
    logging_setup.log_only(logger, f"[{outcome['status']}] {shown}", level=level)


def _log_summary(payload: EnrichPayload) -> None:
    """File only: `cli/` prints it from the payload."""
    logging_setup.log_only(logger, "\n=== Summary ===")
    for outcome in payload["stages"]:
        logging_setup.log_only(logger, f"  {outcome['name']:10s} {outcome['status']}")
    errored = payload["errored"]
    if errored:
        logging_setup.log_only(logger, f"\n{len(errored)} stage(s) errored: {', '.join(errored)}")


# Nonzero if any stage errored: stages don't abort the run, but cron cannot read the summary.
def enrich_verdict(payload: EnrichPayload) -> int:
    return 1 if payload["errored"] else 0
