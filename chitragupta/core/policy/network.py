"""The agent's shell has no network: the programs that reach it, and the
`git` subcommands that do."""

from chitragupta.core.policy import lines

NETWORK = frozenset({"curl", "wget", "ssh", "scp", "rsync", "nc"})
GIT_NETWORK = frozenset(
    {"clone", "fetch", "pull", "push", "ls-remote", "remote", "submodule", "send-email"}
)
_GIT_VALUED = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace"})


def _git_subcommand(args: list[str]) -> str | None:
    words = iter(args)
    for word in words:
        if word in _GIT_VALUED:
            next(words, None)
        elif not word.startswith("-"):
            return word
    return None


def reaches(line: str) -> bool:
    """Whether a program of the line reaches the network."""
    return any(
        program in NETWORK or (program == "git" and _git_subcommand(args) in GIT_NETWORK)
        for program, args in lines.programs(line)
    )
