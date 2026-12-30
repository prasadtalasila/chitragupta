"""The agent's shell has no network: the programs that reach it, and the
`git` subcommands that do."""

from collections.abc import Sequence

from chitragupta.core.policy.line_reader import read

NETWORK = frozenset({"curl", "wget", "ssh", "scp", "rsync", "nc"})
GIT_NETWORK = frozenset(
    {"clone", "fetch", "pull", "push", "ls-remote", "remote", "submodule", "send-email"}
)
_GIT_VALUED = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace"})


def _git_subcommand(args: Sequence[str]) -> str | None:
    words = iter(args)
    for word in words:
        if word in _GIT_VALUED:
            next(words, None)
        elif not word.startswith("-"):
            return word
    return None


def reaches(line: str) -> bool:
    return any(
        program in NETWORK or (program == "git" and _git_subcommand(args) in GIT_NETWORK)
        for program, args in read(line).programs
    )
