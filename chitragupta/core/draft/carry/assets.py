"""Figure files and images that carried text names.

Both drafts in one directory share the files, so nothing is copied. Across
directories each is copied beside the target; identical bytes are reused
and different bytes take the first free `-N`, so no file is overwritten.
The target-side figure name is built from the id, never the source path.
"""

import os
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Literal, TypedDict

from chitragupta.core import config
from chitragupta.core.draft.carry import Answers, CarryRefused, Choice, chose, refs
from chitragupta.core.draft.carry.selection import Span, lines_of, removed
from chitragupta.core.draft.render_output._figures import _FIGURE_MARKER_MD_RE

_FIGURE_FORMS = (".tex", ".txt")
_NOT_A_CAPTION = ("<!--", "%", "#")

Action = Literal["shared", "copied", "reused", "renamed", "dropped", "omitted", "missing"]


class CarriedFile(TypedDict):
    kind: Literal["figure", "image"]
    ref: str
    action: Action
    target: str


@dataclass
class Assets:
    text: str
    answers: Answers = field(default_factory=Answers)
    files: dict[Path, bytes] = field(default_factory=dict)
    carried: list[CarriedFile] = field(default_factory=list)
    choices: list[Choice] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    read: list[Path] = field(default_factory=list)


def _real(path: Path, directory: Path) -> Path:
    if path.is_symlink() or not config.resolves_inside(path, directory):
        raise CarryRefused(  # pragma: no cover-windows
            f"{path} is a symlink or lies outside {directory}; a carry reads and writes "
            "only real files beside a draft."
        )
    return path


def anchored(path: Path) -> Path:
    """`path` absolute and normalised, as the journal spells it when it places it."""
    return Path(os.path.abspath(path))


def canonical(path: Path) -> Path:
    """`path` spelled from the project root even when the person spelled it
    through a symlink to the project, so the journal can place it."""
    here = anchored(path)
    root = config.PROJECT_ROOT.resolve()
    for above in here.parents:
        if above.resolve() == root:
            return config.PROJECT_ROOT / here.relative_to(above)
    return here


def confined(path: Path, directory: Path) -> Path:
    """`path` if it lands inside `directory` with no symlink on the way,
    whether or not it exists yet; a carry writes there. Every folder from
    below `content/drafts/` or `content/dossiers/` is checked, so a symlinked
    topic folder is refused; those two folders themselves may be symlinks."""
    parts = path.relative_to(directory).parts if path.is_relative_to(directory) else ("..",)
    here, there = anchored(path), anchored(directory)
    tops = (anchored(config.DRAFTS_DIR), anchored(config.DOSSIERS_DIR))
    top = next((found for found in tops if there.is_relative_to(found)), there)
    below = here.relative_to(top).parts if here.is_relative_to(top) else ()
    steps = [top.joinpath(*below[: end + 1]) for end in range(len(below))]
    linked = ".." in parts or any(step.is_symlink() for step in steps)
    if not linked and config.resolves_inside(path, directory):
        return path
    raise CarryRefused(
        f"{path} is reached through a symlink or lies outside {directory}; "
        "a carry writes only real files beside a draft."
    )


def inside(path: Path, roots: list[Path]) -> Path:
    """`path`, refused unless it lies in one of `roots`, the directories a
    carry or its Undo writes in, with no symlink on the way."""
    held = [root for root in roots if path.is_relative_to(root)]
    if not held:
        raise CarryRefused(
            f"{path} lies outside the directories a carry writes in; nothing was written."
        )
    return confined(path, max(held, key=lambda found: len(found.parts)))


def _held(path: Path, directory: Path, planned: dict[Path, bytes]) -> bytes | None:
    confined(path, directory)
    if path in planned:
        return planned[path]
    if not path.exists() and not path.is_symlink():
        return None
    return _real(path, directory).read_bytes()


def _free(
    directory: Path, base: PurePosixPath, wanted: dict[str, bytes], state: "Assets"
) -> tuple[PurePosixPath, bool]:
    """The first of `base`, `base-2`, `base-3`, ... whose files are all free,
    or all hold `wanted`'s bytes already (True); every file probed is read."""
    number = 1
    while True:
        name = base if number == 1 else base.with_name(f"{base.name}-{number}")
        probed = {suffix: directory / f"{name}{suffix}" for suffix in wanted}
        state.read += probed.values()
        held = {suffix: _held(path, directory, state.files) for suffix, path in probed.items()}
        if held == wanted:
            return name, True
        if all(found is None for found in held.values()):
            return name, False
        number += 1


def _wanted(directory: Path, base: str, suffixes: tuple[str, ...], state: Assets) -> dict:
    wanted = {}
    for suffix in suffixes:
        path = directory / f"{base}{suffix}"
        if path.exists() or path.is_symlink():
            state.read.append(_real(path, directory))
            wanted[suffix] = path.read_bytes()
    return wanted


def _placed(
    kind: str, base: PurePosixPath, wanted: dict[str, bytes], target_dir: Path, state: Assets
) -> tuple[str, Action]:
    name, reused = _free(target_dir, base, wanted, state)
    if name != base:
        taken = state.answers.on_clash
        state.choices.append(chose("on_clash", f"{kind} clash", str(base), taken))
        if taken != "rename":
            return base.as_posix(), "reused" if taken == "reuse" else "omitted"
    if not reused:
        for suffix in wanted:
            confined(target_dir / f"{name}{suffix}", target_dir)
        state.files.update({target_dir / f"{name}{suffix}": raw for suffix, raw in wanted.items()})
    return name.as_posix(), "reused" if reused else "copied" if name == base else "renamed"


def _marker(line: str) -> str | None:
    match = _FIGURE_MARKER_MD_RE.fullmatch(line.rstrip("\r\n"))
    return match.group(1) if match else None


def _dropped(text: str, ref: str) -> str:
    """`text` without any marker naming `ref` and the caption line under each."""
    lines = lines_of(text)
    while (at := next((i for i, row in enumerate(lines) if _marker(row) == ref), -1)) >= 0:
        end = at + 1
        following = lines[end].strip() if end < len(lines) else ""
        if following and not following.startswith(_NOT_A_CAPTION):
            end += 1
        lines = removed(lines, Span(at + 1, end))
    return "".join(lines)


def _duplicate(state: Assets, final: str) -> str:
    taken = state.answers.on_duplicate_figure
    state.choices.append(chose("on_duplicate_figure", "figure already shown", final, taken))
    return taken


def _figure(ref: str, dirs: tuple[Path, Path], shown: list[str], state: Assets) -> None:
    source_dir, target_dir = dirs
    refs.checked(ref, "figure")
    action: Action = "shared"
    final = ref
    if source_dir.resolve() != target_dir.resolve():
        wanted = _wanted(source_dir, ref, _FIGURE_FORMS, state)
        if not wanted:
            action = "missing"
            state.warnings.append(f"Figure {ref} has neither .tex nor .txt beside the source.")
        else:
            base = PurePosixPath("figures", PurePosixPath(ref).name)
            final, action = _placed("figure", base, wanted, target_dir, state)
    if action == "omitted":
        state.text = _dropped(state.text, ref)
        state.warnings.append(f"Figure {ref} is left out; a reference to it prints unresolved.")
    elif final in shown and _duplicate(state, final) == "drop":
        state.text = _dropped(state.text, ref)
        action = "dropped"
    elif final != ref:
        state.text = refs.renamed_figure(state.text, ref, final)
    state.carried.append(CarriedFile(kind="figure", ref=ref, action=action, target=final))


def _image(spelled: str, dirs: tuple[Path, Path], state: Assets) -> None:
    source_dir, target_dir = dirs
    path = refs.checked(refs.image_path(spelled), "image")
    action: Action = "shared"
    final = spelled
    if source_dir.resolve() != target_dir.resolve():
        stem = path.with_suffix("")
        wanted = _wanted(source_dir, str(stem), (path.suffix,), state)
        if not wanted:
            action = "missing"
            state.warnings.append(f"Image {spelled} is not a file beside the source.")
        else:
            name, action = _placed("image", stem, wanted, target_dir, state)
            if action == "omitted":
                state.text = refs.without_image(state.text, spelled)
            elif action == "renamed":
                spelled_path = PurePosixPath(spelled)
                number = PurePosixPath(name).name[len(stem.name) :]
                final = str(spelled_path.with_stem(spelled_path.stem + number))
                state.text = refs.renamed_image(state.text, spelled, final)
    state.carried.append(CarriedFile(kind="image", ref=spelled, action=action, target=final))


def plan_assets(
    text: str, source: Path, target: Path, target_text: str, answers: Answers
) -> Assets:
    state = Assets(text=text, answers=answers)
    dirs = (source.parent, target.parent)
    shown = refs.figure_markers(target_text)
    for ref in refs.figure_markers(text):
        _figure(ref, dirs, shown, state)
    for spelled in refs.images(state.text):
        _image(spelled, dirs, state)
    if not state.text.strip():
        raise CarryRefused(
            "The target already shows every figure selected; nothing is left to carry."
        )
    return state
