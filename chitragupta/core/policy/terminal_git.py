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
    | {"mv", "rm", "branch", "tag", "describe", "shortlog"}
)
# Options that run a program or write a file, refused in any abbreviation.
_RUNNERS = (
    *("--open-files-in-pager", "--output", "--ext-diff", "--textconv", "--exec"),
    *("--upload-pack", "--receive-pack", "--config-env"),
)
_GLOBALS = frozenset({"--no-pager", "-P", "--paginate"})
_LISTING = frozenset(
    {"-l", "--list", "-a", "--all", "-r", "--remotes", "-v", "-vv", "--verbose", "--show-current"}
)
_TAINTS = ("alias", "git_config", "include.path", "includeif")
_SUBSTITUTION = ("<(", ">(")
_MESSAGE = frozenset({"-m", "--message", "-F", "--file"})
_SETTERS = frozenset({"export", "declare", "typeset", "local", "readonly", "setenv", "set", "env"})


def _runs_git(word: str) -> bool:
    return any(name == "git" or name.startswith("git-") for name in lines.names(word))


def _subcommand_at(after: list[str]) -> int:
    at = 0
    while at < len(after) and after[at] in _GLOBALS:
        at += 1
    return at


# The words git reads before `--`, without a commit message's value: only
# `commit` and `tag` take one; elsewhere `-m` is a flag and the next word is read.
def _read_by_git(after: list[str]) -> list[str]:
    at = _subcommand_at(after)
    messages = after[at : at + 1] in (["commit"], ["tag"])
    found, skip = [], False
    for word in after:
        if word == "--":
            break
        if not skip:
            found.append(word)
        skip = messages and not skip and word in _MESSAGE
    return found


# Git reads PAGER, EDITOR, HOME, PATH and more, so a line that runs git may
# set no variable for it.
def _sets_environment(parts: list[list[str]]) -> bool:
    return any(part and (lines.ASSIGNMENT.match(part[0]) or part[0] in _SETTERS) for part in parts)


def _runs_program(word: str) -> bool:
    name = word.split("=", 1)[0]
    runs = any(name.startswith(o) or lines.abbreviates(name, o) for o in _RUNNERS)
    return runs or word.startswith("-O")


def _plain(words: list[str]) -> bool:
    after = words[1:]
    at = _subcommand_at(after)
    if words[0] != "git" or sum(map(_runs_git, words)) > 1:
        return False
    if at == len(after):
        return True
    sub, rest = after[at], after[at + 1 :]
    if sub not in SUBCOMMANDS or any(map(_runs_program, _read_by_git(rest))):
        return False
    return sub not in ("branch", "tag") or all(word in _LISTING for word in rest)


# A `GIT_*` variable set anywhere (`GIT_PAGER=`, `export`, `env`) can run a
# program from git, so it is refused even on a line that does not run git.
def refusal(line: str, parts: list[list[str]]) -> str | None:
    """Why a line that runs git or sets git's environment is refused, or
    None when it does neither or runs only plain listed git commands."""
    words = [word.casefold() for part in parts for word in part]
    if any(word.startswith("git_") for word in words):
        return GIT_UNREAD
    if not any(_runs_git(word) for word in words):
        return None
    if any(taint in word for word in words for taint in _TAINTS):
        return GIT_UNREAD
    if any(mark in line for mark in _SUBSTITUTION) or _sets_environment(parts):
        return GIT_UNREAD
    for part in parts:
        for at, word in enumerate(part):
            if _runs_git(word) and "clean" in _read_by_git(part[at + 1 :]):
                return GIT_CLEAN
    if all(_plain(part) for part in parts if any(_runs_git(word) for word in part)):
        return None
    return GIT_UNREAD
