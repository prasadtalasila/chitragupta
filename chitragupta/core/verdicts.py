"""The exit code a command's payload earns, one table. A refusal raises; a verdict is a value the
payload carries.
"""

import importlib
from collections.abc import Mapping

# The help-tree path -> "module:function". A row's module is imported only when its verb exits, so
# `draft gate` never pays for another verb's imports.
VERDICTS: dict[str, str] = {
    "corpus discover": "chitragupta.core.corpus.discover:discover_verdict",
    "corpus ledger": "chitragupta.core.corpus.ledger_view:ledger_verdict",
    "corpus sync": "chitragupta.core.corpus.sync:sync_verdict",
    "corpus topics": "chitragupta.core.corpus.seed_topics:topics_verdict",
    "draft book assemble": "chitragupta.core.draft.book._run:book_assemble_verdict",
    "draft carry": "chitragupta.core.draft.carry.command:carry_verdict",
    "draft dossier apply-renames": (
        "chitragupta.core.draft.dossier._renames:dossier_apply_renames_verdict"
    ),
    "draft dossier brief": "chitragupta.core.draft.dossier._brief:dossier_brief_verdict",
    "draft dossier outline": "chitragupta.core.draft.dossier._outline:dossier_outline_verdict",
    "draft dossier prune": "chitragupta.core.draft.dossier._prune:dossier_prune_verdict",
    "draft dossier stage": ("chitragupta.core.draft.dossier._stage_command:dossier_stage_verdict"),
    "draft dossier status": "chitragupta.core.draft.dossier._status:dossier_status_verdict",
    "draft dossier style": "chitragupta.core.draft.style.learnt:dossier_style_verdict",
    "draft gate": "chitragupta.core.draft.citation_gate:gate_verdict",
    "draft registry build": "chitragupta.core.draft.registry._commands:registry_build_verdict",
    "draft spec align": "chitragupta.core.draft.spec._align:spec_align_verdict",
    "draft spec status": "chitragupta.core.draft.spec._commands:spec_status_verdict",
    "draft unit accept-many": "chitragupta.core.draft.unit._accept_many:unit_accept_many_verdict",
    "draft unit status": "chitragupta.core.draft.unit._commands:unit_status_verdict",
    "enrich": "chitragupta.core.corpus.enrich.run:enrich_verdict",
    "install": "chitragupta.core.install:install_verdict",
    "profile author check": "chitragupta.core.profile.cards:card_check_verdict",
    "profile card check": "chitragupta.core.profile.cards:card_check_verdict",
    "figure sync": "chitragupta.core.figure._commands:figure_sync_verdict",
}


def exit_code(verb: str, payload: Mapping[str, object]) -> int:
    """0 without a row."""
    row = VERDICTS.get(verb)
    if row is None:
        return 0
    module, _, function = row.partition(":")
    return getattr(importlib.import_module(module), function)(payload)
