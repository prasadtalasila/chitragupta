"""`decide`'s read rule: a file read, a search tool's root, and a plain
shell read line, recursive or not, judged against the read and search
roots."""

from pathlib import Path

from chitragupta.core.policy import cards, homes, lines, reach
from chitragupta.core.policy.actions import Decision, Layout

_ALLOW = Decision("allow", "read_root")


def _outside() -> Decision:
    return Decision("ask", "read_outside", card=cards.why("read_outside"))


def _deny(reason: cards.Reason, word: str = "") -> Decision:
    return Decision("deny", reason, message=cards.message(reason, word))


def resolved(layout: Layout, path: str) -> Path:
    return (layout.base / homes.expanded(path, layout.home)).resolve()


def _within(path: Path, base: Path) -> bool:
    return path.is_relative_to(base.resolve())


# A search, or a path holding an expansion the harness may make where the
# policy does not, keeps to the search roots.
def read(path: Path, layout: Layout, wide: bool = True) -> Decision:
    if reach.private_path(path, layout):
        return _deny("scope_file")
    if reach.secret_file(path, layout):
        shown = path.relative_to(layout.root.resolve()) if _within(path, layout.root) else path
        return _deny("secret_file", shown.as_posix())
    roots = reach.read_roots(layout) if wide else reach.search_roots(layout)
    if any(_within(path, root) for root in roots) or path == (layout.root / "AGENTS.md").resolve():
        return _ALLOW
    return _outside()


# A recursive read line allows only where every start's whole tree, walked
# with its links, stays in the project and holds no secret file.
def search(line: str, layout: Layout) -> Decision:
    found = lines.read_line(line)
    if found is None:
        return _outside()
    paths = [resolved(layout, path) for path in found[1]]
    decided = [read(path, layout, wide=False) for path in paths]
    denied = [decision for decision in decided if decision.verdict == "deny"]
    if denied:
        return denied[0]
    if all(d.verdict == "allow" for d in decided) and all(
        reach.search_stays(path, layout) for path in paths
    ):
        return _ALLOW
    return _outside()


def shell_read(line: str, layout: Layout) -> Decision | None:
    found = lines.read_line(line)
    if found is None:
        return None
    paths = [resolved(layout, path) for path in found[1]]
    decided = [read(path, layout) for path in paths]
    denied = [decision for decision in decided if decision.verdict == "deny"]
    if denied:
        return denied[0]
    # A `grep` on a directory recurses where GREP_OPTIONS still counts.
    if found[0] == "grep" and any(path.is_dir() for path in paths):
        return _outside()
    if any(decision.verdict != "allow" for decision in decided):
        return None
    return _ALLOW
