"""What a set of edits would change, what blocks saving it, and what to warn of."""

import os
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core.refusals import Refusal
from chitragupta.core.settings import SETTINGS, available, by_name, child, file, values

# The loader itself, so a save can never produce a file it refuses.
LOAD = "import chitragupta.core.config"
MOVES = ("bib.path", "content.dir")


@dataclass(frozen=True)
class Change:
    name: str
    old: str
    new: str


@dataclass(frozen=True)
class Review:
    changes: tuple[Change, ...]
    errors: dict[str, str]
    warnings: tuple[str, ...]
    found: dict[str, object]


def _unsafe(root: Path, value: str) -> str | None:
    if value.startswith("~"):
        return 'content.dir: "~" is not expanded here; write the full path'
    root = root.resolve()
    folder = (root / value).resolve()
    if folder == Path(folder.anchor):
        return "content.dir must not be the root of a drive"
    home = Path.home().resolve()
    if root.is_relative_to(folder) or home.is_relative_to(folder):
        return "content.dir must not be the project, your home folder, or a folder above either"
    below = folder.relative_to(root) if folder.is_relative_to(root) else folder
    if any(part.startswith(".") for part in below.parts):
        return "content.dir must not be a hidden folder"
    return None


def _apply(current: file.Current, edits: dict[str, str]) -> tuple[dict, dict[str, str]]:
    found, errors = dict(current.values), {}
    for setting in SETTINGS:
        name = setting.name
        if name not in edits and isinstance(found[name], values.Wrong):
            errors[name] = f"{name} holds {found[name]}, which is not a value it takes"
            continue
        try:
            text = edits[name] if name in edits else values.to_text(found[name])
            found[name] = values.parse(setting, text)
        except Refusal as exc:
            errors[name] = str(exc)
    return found, errors


def _load_error(root: Path, text: str) -> str | None:
    overrides = {setting.env for setting in SETTINGS} | {"CONFIG_PATH"}
    env = {key: value for key, value in os.environ.items() if key not in overrides}
    env["CONFIG_PATH"] = "{scratch}/config.toml"
    result = child.run(root, ("-c", LOAD), env, {"config.toml": text})
    if result.returncode == 0:
        return None
    last = result.stderr.strip().splitlines()
    return last[-1].partition("ConfigValueError: ")[2] or last[-1] if last else "cannot be loaded"


def _warnings(root: Path, current: file.Current, changes: tuple[Change, ...]) -> tuple[str, ...]:
    found = [f"the unknown key {name} will be dropped" for name in current.unknown]
    found += [
        f"{s.env} is set in the environment and overrides {s.name}"
        for s in SETTINGS
        if s.env in os.environ
    ]
    content = os.environ.get("CONTENT_DIR") or str(current.values["content.dir"])
    ledger = (root / content / "ledger.sqlite").is_file()
    for change in changes:
        if ledger and change.name in MOVES:
            found.append(f"{change.name} changes, and existing files are not moved")
        if by_name(change.name).kind == "model":
            found.append(f"{change.name} changes, which may download model files")
    return tuple(found)


def _not_installed(current: file.Current, found: dict) -> dict[str, str]:
    """Only a changed value: one the file already holds stays, and blocks nothing."""
    absent = available.missing()
    reasons = {
        s.name: available.unusable(s, found[s.name], absent)
        for s in SETTINGS
        if found[s.name] != current.values[s.name]
    }
    return {name: reason for name, reason in reasons.items() if reason}


def review(root: Path, current: file.Current, edits: dict[str, str]) -> Review:
    for name in edits:
        by_name(name)
    found, errors = _apply(current, edits)
    errors = _not_installed(current, found) | errors
    # Only a change: a folder already in use must not block every other save.
    moved = found["content.dir"] != current.values["content.dir"]
    check = moved and "content.dir" not in errors
    unsafe = _unsafe(root, str(found["content.dir"])) if check else None
    if unsafe:
        errors["content.dir"] = unsafe
    changes = tuple(
        Change(name, values.to_text(current.values[name]), values.to_text(found[name]))
        for name in found
        if name not in errors and found[name] != current.values[name]
    )
    if not errors:
        refused = _load_error(root, file.render(found))
        if refused:
            errors["config.toml"] = refused
    return Review(changes, errors, _warnings(root, current, changes), found)
