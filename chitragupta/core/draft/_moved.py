"""Reading a person's file from the place it had before it moved to `content/style/`."""

from pathlib import Path

from chitragupta.core import config, events, results


def shown(path: Path) -> str:
    """As a person would type it from the project."""
    try:
        return path.relative_to(config.PROJECT_ROOT).as_posix()
    except ValueError:
        return str(path)


def same(new: Path, old: Path) -> bool:
    """One file under both names, as when a person linked one folder to the other."""
    try:
        return new.samefile(old)
    except FileNotFoundError:
        return False


def place(new: Path, old: Path) -> Path:
    """The one to read. The new one wins whatever it holds: falling back from a damaged file would
    hide the damage.
    """
    if not old.exists() or same(new, old):
        return new
    if new.exists():
        found, said = new, f"is not read: {shown(new)} is. Merge the two, then delete the old one."
    else:
        found, said = old, f"is read, but its place is now {shown(new)}. Move it there."
    if results.once(("moved", old)):
        events.note(f"[note] {shown(old)} {said}")
    return found


def delete_old(new: Path, old: Path) -> None:
    """Only after `new` is written whole."""
    try:
        if not same(new, old):
            old.unlink(missing_ok=True)
    except OSError as exc:
        events.note(
            f"[note] {shown(old)} could not be deleted ({exc.strerror}). "
            f"{shown(new)} is read now, so delete the old one."
        )
