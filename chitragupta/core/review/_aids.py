"""Each review aid's builder by name, for a caller that runs an aid without
its command (`agenda --baseline`'s refresh).

Paths, not imports: a builder is loaded only when it is called, so this
table costs nothing at import and closes no cycle through `agenda`.
"""

import importlib
from collections.abc import Callable
from typing import Any

from chitragupta.core import review
from chitragupta.core.refusals import ToolMissing, UsageRefused

BUILDERS = {
    "provenance": "chitragupta.core.review.citation_provenance:build_provenance",
    "verbatim": "chitragupta.core.review.verbatim_check:build_verbatim_scan",
    "coverage": "chitragupta.core.review.citation_coverage:build_coverage",
    "synthesis": "chitragupta.core.review.synthesis:build_synthesis",
    "figure": "chitragupta.core.review.figure_layout:build_figure",
    "uncited": "chitragupta.core.review.uncited_prose:build_uncited",
    "quotation": "chitragupta.core.review.quotation:build_quotation",
    "agenda": "chitragupta.core.review.agenda:build_agenda",
    "support": "chitragupta.core.review.claim_support:build_support",
    "union": "chitragupta.core.review.citekey_union:build_union",
    "digest": "chitragupta.core.review.verbatim_digest:build_digest",
    "authorship": "chitragupta.core.review.authorship:build_authorship",
}

# The refusal each aid's own command prints and exits on without filing;
# its cli module's REFUSALS says how it prints.
NOT_RUN = {"verbatim": UsageRefused, "support": ToolMissing}

# A raise, not an assert, which `python -O` strips.
if set(BUILDERS) != set(review.AIDS):
    raise RuntimeError(
        "the aid builders and review.AIDS have drifted apart: "
        f"{sorted(set(BUILDERS) ^ set(review.AIDS))}."
    )


def builder(aid: str) -> Callable[..., Any]:
    module, _, name = BUILDERS[aid].partition(":")
    return getattr(importlib.import_module(module), name)
