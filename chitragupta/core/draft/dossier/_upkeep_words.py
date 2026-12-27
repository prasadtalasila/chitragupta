"""One sentence for what each upkeep job found or did, which its own command and `dossier upkeep`
share.
"""

from collections.abc import Iterable
from typing import Protocol

NO_RENAME = "No recorded rename applies to this draft."
NOTHING_TO_PRUNE = "Nothing to prune."
NO_FILE = "[style].acronyms is not set in config.toml, so you have no acronyms file to add to."


class Renamed(Protocol):
    new: str
    same_pdf: bool


def counted(count: int, noun: str) -> str:
    return f"{count} {noun}{'' if count == 1 else 's'}"


def renamed(applied: "Iterable[Renamed]", refused: dict[str, str]) -> str:
    done = list(applied)
    parts = [f"Renamed {counted(len(done), 'citekey')} in the draft and its dossier."]
    moved = [each.new for each in done if not each.same_pdf]
    if moved:
        parts.append(f"The PDF of {', '.join(moved)} changed, so check its quotes.")
    said = parts if done else []
    said += [f"{reason}." for reason in refused.values()]
    return " ".join(said) or NO_RENAME


def renamable(count: int, refused: int) -> str:
    said = [f"{counted(count, 'citekey')} {'was' if count == 1 else 'were'} renamed."]
    left = [f"{counted(refused, 'recorded rename')} cannot be applied."]
    return " ".join((said if count else []) + (left if refused else [])) or NO_RENAME


def pruned(count: int) -> str:
    return f"Removed the notes on {counted(count, 'paper')} from evidence.md."


def prunable(count: int, left: int) -> str:
    if count:
        return f"evidence.md has notes on {counted(count, 'paper')} the draft does not cite."
    if left:
        named = f"the dossier names {counted(left, 'paper')} the draft does not cite"
        return f"Nothing to prune, but {named}."
    return NOTHING_TO_PRUNE


def acronyms_said(count: int, *, added: bool) -> str:
    if not count:
        return "No new acronym to suggest."
    if added:
        return f"Added {counted(count, 'acronym')} to your acronyms file."
    return (
        f"{counted(count, 'acronym')} {'is' if count == 1 else 'are'} not in your vocabulary yet."
    )
