"""Which module implements each review aid: the one name->module map (#850).

`review.AIDS` owns the names and suffixes and stays import-light for
`dossier`; this maps each aid to its `cli/` module and `--help` line.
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

# Keyed by review.AIDS, so no aid appears without its report suffix. Help
# strings live in chitragupta/cli/command_help.py, so `chitragupta --help`
# imports no aid.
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
    }.items()
}

# Verbs beside the aids: they file no report, so they have no suffix in
# review.AIDS and the drift check below leaves them out.
VERBS = {
    "activity": (activity, verbs("review")["activity"]),
    "sources": (sources, verbs("review")["sources"]),
    "candidates": (candidates, verbs("review")["candidates"]),
    "uncited-cards": (uncited_cards, verbs("review")["uncited-cards"]),
    "verbatim-cards": (verbatim_cards, verbs("review")["verbatim-cards"]),
    "feedback": (feedback, verbs("review")["feedback"]),
}

# A raise, not an assert, which `python -O` strips: this alone stops a
# report being filed under a name the layer cannot find.
if set(AIDS) != set(review.AIDS):
    raise RuntimeError(
        "the entry point's subcommands and review.AIDS have drifted apart: "
        f"{sorted(set(AIDS) ^ set(review.AIDS))}. AIDS owns the report suffixes, "
        "so a subcommand missing from it would write a report nothing can find."
    )
