"""`--for-draft`'s scope resolution. Runs before the pipeline lock is taken."""

from __future__ import annotations

import logging
from pathlib import Path

from chitragupta.core.progname import prog_for
from chitragupta.core.draft import citation_gate
from chitragupta.core import config
from chitragupta.core.corpus import logging_setup
from chitragupta.core.refusals import Refusal

# A fixed name, not __name__: the scope lines are `chitragupta.enrich` records in
# logs/pipeline.log.
logger = logging.getLogger("chitragupta.enrich")

# The stages --for-draft refuses to run over a subset: each writes one whole-corpus artefact whose
# partial form is indistinguishable from the complete one.
SCOPE_REFUSED = (
    "embed",
    "bertopic",
    "extract-keywords",
    "seed-topics",
    "converge",
    "topic-graph",
)

# An empty scope stops the run only if some selected stage would use it.
CORPUS_STAGES = (
    "docling",
    "embed",
    "bertopic",
    "extract-keywords",
    "seed-topics",
    "converge",
    "topic-graph",
)

# 3, not 2: argparse and runlock.EXIT_ALREADY_RUNNING use 2, and only "someone holds the lock" is
# worth retrying.
EXIT_BAD_SCOPE = 3


class ScopeRefused(Refusal):
    exit_code = EXIT_BAD_SCOPE


def draft_citekeys(path: Path) -> set[str]:
    r"""The hard gate's own reader, so the scope is exactly what the gate checks. Whole-document, so
    a `\citep` wrapped across lines contributes every key.
    """
    return {
        key for _, key in citation_gate.extract_citekeys_for(path, path.read_text(encoding="utf-8"))
    }


def resolve_scope(for_draft: str, selected: set[str]) -> set[str]:
    """Runs before the lock: it depends only on the named file, so a sync need not wait."""
    # Refused against the stages the user *typed*: a bare --for-draft selects docling alone and
    # never reaches this branch.
    refused = sorted(selected & set(SCOPE_REFUSED))
    if refused:
        raise ScopeRefused(
            f"--for-draft cannot scope {' or '.join(refused)}: "
            f"{'they each build' if len(refused) > 1 else 'it builds'} one whole-corpus "
            "artefact, and a partial one is indistinguishable from a complete one. Run "
            "them as separate commands:\n"
            f"      {prog_for('enrich')} --for-draft {for_draft} --stages docling\n"
            f"      {prog_for('enrich')} --stages {','.join(refused)}"
        )

    draft_path = Path(for_draft)
    try:
        scope = draft_citekeys(draft_path)
    except OSError as exc:
        raise ScopeRefused(f"cannot read --for-draft {draft_path}: {exc}") from exc
    except UnicodeDecodeError as exc:
        # Separate: UnicodeDecodeError escapes the clause above, and errors="replace" would
        # silently scope to wrong citekeys.
        raise ScopeRefused(
            f"cannot read --for-draft {draft_path} as UTF-8: {exc}\n"
            "      Every draft this pipeline writes is UTF-8, so this one came from "
            "somewhere else -- re-save it in that encoding."
        ) from exc
    if not scope:
        raise ScopeRefused(
            f"no citations found in {draft_path} -- nothing to scope the run to. "
            "Drop --for-draft to enrich the whole corpus."
        )
    return scope


def scope_corpus(docs: list, scope: set[str], for_draft: str, selected: set[str]) -> list:
    """Filtered here, not in build_corpus(), so the count can say what was left out. Raises
    `ScopeRefused` when a corpus stage was asked to run over nothing.
    """
    total = len(docs)
    docs = [doc for doc in docs if doc.citekey in scope]
    logging_setup.say(
        logger,
        f"Corpus: {len(docs)} of {total} doc(s) from {config.BIB_FILE_PATH} "
        f"-- scoped to {for_draft}",
    )

    # Named, not just counted: a draft predating a re-export can cite keys the ledger lacks.
    unknown = sorted(scope - {doc.citekey for doc in docs})
    if unknown:
        logging_setup.say(
            logger,
            f"  {len(unknown)} cited citekey(s) are not in the ledger and cannot be "
            f"enriched: {', '.join(unknown)}",
            level=logging.WARNING,
        )
    if not docs and selected & set(CORPUS_STAGES):
        message = (
            "nothing to enrich -- re-export your bibliography and run "
            f"`{prog_for('corpus')} sync` first."
        )
        # The refusal is printed by `cli/`.
        logging_setup.log_only(logger, f"  {message}", level=logging.WARNING)
        raise ScopeRefused(message)
    return docs
