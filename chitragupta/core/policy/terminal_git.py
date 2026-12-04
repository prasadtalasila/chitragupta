"""The terminal git rule for Codex and OpenCode, which cannot ask: a line
that runs git passes only as a plain `git` with a listed subcommand, since
aliases, config, wrappers and new options can each hide a `git clean`."""

from chitragupta.core.policy import lines

GIT_CLEAN = (
    "Refused: `git clean` deletes untracked files, the ledger and drafts among them; "
    "run it yourself."
)
GIT_UNREAD = (
    "Refused: this line runs git in a form the policy cannot read (only a plain `git` "
    "with a listed subcommand passes), which this harness cannot ask about."
)
SUBCOMMANDS = frozenset(
    {"status", "add", "commit", "log", "diff", "show", "rev-parse", "ls-files", "blame"}
    | {"mv", "rm", "branch", "tag", "describe", "shortlog", "grep"}
)
_GLOBALS = frozenset({"--no-pager", "-P", "--paginate"})
_LISTING = frozenset({"-l", "--list", "-a", "--all", "-r", "--remotes", "-v", "-vv"})
_LISTING |= {"--verbose", "--show-current"}
_TAINTS = ("alias", "git_config", "include.path", "includeif")
_MESSAGE = frozenset({"-m", "--message", "-F", "--file"})


def _runs_git(word: str) -> bool:
    return any(name == "git" or name.startswith("git-") for name in lines.names(word))


# The words git reads before `--`, without a commit message's value.
def _read_by_git(after: list[str]) -> list[str]:
    found, skip = [], False
    for word in after:
        if word == "--":
            break
        if not skip:
            found.append(word)
        skip = not skip and word in _MESSAGE
    return found


def _plain(words: list[str]) -> bool:
    after = words[1:]
    at = 0
    while at < len(after) and after[at] in _GLOBALS:
        at += 1
    if words[0] != "git":
        return False
    if at == len(after):
        return True
    sub, rest = after[at], after[at + 1 :]
    if sub not in SUBCOMMANDS:
        return False
    return sub not in ("branch", "tag") or all(word in _LISTING for word in rest)


def refusal(parts: list[list[str]]) -> str | None:
    """Why a line that runs git is refused, or None when it runs none or
    only plain listed git commands."""
    words = [word for part in parts for word in part]
    if not any(_runs_git(word) for word in words):
        return None
    if any(taint in word.casefold() for word in words for taint in _TAINTS):
        return GIT_UNREAD
    for part in parts:
        at = next((i for i, word in enumerate(part) if _runs_git(word)), None)
        if at is not None and "clean" in _read_by_git(part[at + 1 :]):
            return GIT_CLEAN
    if all(_plain(part) for part in parts if any(_runs_git(word) for word in part)):
        return None
    return GIT_UNREAD
