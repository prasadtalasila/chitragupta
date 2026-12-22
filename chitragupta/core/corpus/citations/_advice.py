"""What a person can do about one paper, in the words both surfaces show."""

from chitragupta.core.corpus.citations._papers import SEPARATOR, Paper, items


def advice_for(paper: Paper, lock: str, build: str) -> list[str]:
    """`lock` is where a person pins an OpenAlex ID; `build` rebuilds the network."""
    if paper["kind"] == "external":
        return [_outside(paper)]
    advice = []
    if paper["values"].get("matched") is False:
        advice.append(_unmatched(paper, lock, build))
    if not paper["in_ledger"]:
        advice.append(
            "Not in the ledger. A corpus sync records it if it is still in your bibliography."
        )
    return advice


def _known(paper: Paper, name: str) -> str:
    return SEPARATOR.join(items(paper["values"].get(name, "")))


def _outside(paper: Paper) -> str:
    own = _known(paper, "maybe_corpus")
    if own:
        return f"This may be your own {own}, which has no OpenAlex match yet."
    return (
        "Not in your corpus, so a draft cannot cite it. To use it, add it to your "
        "reference manager, import, then sync."
    )


def _unmatched(paper: Paper, lock: str, build: str) -> str:
    holder = _known(paper, "same_work_as")
    if holder:
        return (
            f"Not matched to an OpenAlex paper: {holder} already holds the same work. "
            "If they are one paper, keep one of them in your reference manager and import "
            f"again. Then rebuild the network: {build}"
        )
    candidates = ", ".join(items(paper["values"].get("candidates", [])))
    reason, missing = _known(paper, "unmatched_reason"), _known(paper, "missing_fields")
    return (
        "Not matched to an OpenAlex paper. "
        + (f"Reason: {reason}. " if reason else "")
        + (f"Missing fields: {missing}. " if missing else "")
        + "To fix it, add the DOI in your reference manager and import again, or pin its "
        f"OpenAlex ID in {lock}"
        + (f"; the candidates are {candidates}" if candidates else "")
        + f". Then rebuild the network: {build}"
    )
