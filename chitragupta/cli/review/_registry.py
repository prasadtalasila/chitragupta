"""The one map from each review aid to its `cli/` module. `review.AIDS` owns the names and stays
import-light for `dossier`.
"""

from chitragupta.core import review
from chitragupta.cli.command_help import verbs
from chitragupta.cli.review import (
    activity,
    agenda,
    coverage,
    candidates,
    digest,
    feedback,
    figure,
    provenance,
    quotation,
    reader,
    results,
    authorship,
    sources,
    support,
    synthesis,
    uncited,
    uncited_cards,
    union,
    verbatim,
    verbatim_cards,
)

# Keyed by review.AIDS, so no aid appears without its report suffix.
AIDS = {
    aid: (module, verbs("review")[aid])
    for aid, module in {
        "provenance": provenance,
        "verbatim": verbatim,
        "coverage": coverage,
        "synthesis": synthesis,
        "figure": figure,
        "uncited": uncited,
        "quotation": quotation,
        "agenda": agenda,
        "support": support,
        "union": union,
        "digest": digest,
        "authorship": authorship,
        "reader": reader,
    }.items()
}

# Verbs beside the aids: they file no report, so they have no suffix in review.AIDS and the drift
# check below leaves them out.
VERBS = {
    "activity": (activity, verbs("review")["activity"]),
    "results": (results, verbs("review")["results"]),
    "sources": (sources, verbs("review")["sources"]),
    "candidates": (candidates, verbs("review")["candidates"]),
    "uncited-cards": (uncited_cards, verbs("review")["uncited-cards"]),
    "verbatim-cards": (verbatim_cards, verbs("review")["verbatim-cards"]),
    "feedback": (feedback, verbs("review")["feedback"]),
}

# A raise, not an assert, which `python -O` strips.
if set(AIDS) != set(review.AIDS):
    raise RuntimeError(
        "the entry point's subcommands and review.AIDS have drifted apart: "
        f"{sorted(set(AIDS) ^ set(review.AIDS))}. AIDS owns the report suffixes, "
        "so a subcommand missing from it would write a report nothing can find."
    )
