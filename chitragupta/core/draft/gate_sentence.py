"""A citation check's result as one plain sentence, for a reader who has not met the ledger."""

from collections.abc import Sequence


def said(citations: int, unknown: Sequence[str]) -> str:
    """`unknown` holds one key per citation that failed, repeats included. A failing sentence ends
    on its citekey with no full stop, so the key can be copied whole.
    """
    if not citations:
        return "The draft cites nothing yet."
    if not unknown:
        if citations == 1:
            return "The one citation is in your corpus."
        return f"All {citations} citations are in your corpus."
    keys = list(dict.fromkeys(unknown))
    named = keys[0] + (f" and {len(keys) - 1} more" if len(keys) > 1 else "")
    if citations == 1:
        return f"The one citation is not a parsed paper in your corpus: {named}"
    if len(unknown) == 1:
        return f"1 of {citations} citations is not a parsed paper in your corpus: {named}"
    return (
        f"{len(unknown)} of {citations} citations are not parsed papers in your corpus: {named}"
    )
