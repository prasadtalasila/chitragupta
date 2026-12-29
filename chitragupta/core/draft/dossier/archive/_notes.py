"""What an export says of the names it packed."""

from chitragupta.core import events
from chitragupta.core.draft.dossier.archive._portable import has_control, unfit
from chitragupta.core.draft.dossier.archive._saved import listed


def note_names(names: list[str]) -> None:
    """Never a refusal: the name may be inside a version, where nobody can rename it."""
    odd = [name for name in names if unfit(name, windows=True)]
    control = [name for name in odd if has_control(name)]
    if control:
        events.note(
            "This backup cannot be restored until each file with a control character in its name "
            f"is renamed: {listed(control)}."
        )
    windows = [name for name in odd if not has_control(name)]
    if windows:
        events.note(
            "This backup cannot be restored on Windows as it is, since no file there can have the "
            f"name of {listed(windows)}."
        )
