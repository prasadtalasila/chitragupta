"""Which options leave a recursive search a read: an allowlist per program,
since `find -delete`, `fd -x`, `rg --pre` and `ack --pager` run a program
or write a file, and an option not listed may too. A long option must be
named in full: an abbreviation is not matched, so it is not a read."""

import re
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core.policy import homes, lines


@dataclass(frozen=True)
class Options:
    # Short letters that read; those that take a value end their cluster.
    short: str
    valued: str
    long: frozenset[str]


_GREP = Options(
    "rRniIlLcvwxEFGPoqshHzZTUab" + "e" + "f" + "m" + "A" + "B",
    "efmAB",
    frozenset(
        "--recursive --dereference-recursive --line-number --ignore-case --no-ignore-case "
        "--files-with-matches --files-without-match --count --invert-match --word-regexp "
        "--line-regexp --extended-regexp --fixed-strings --basic-regexp --perl-regexp "
        "--only-matching --quiet --silent --no-messages --no-filename --with-filename "
        "--null --null-data --initial-tab --text --binary --byte-offset --regexp --file "
        "--max-count --after-context --before-context --include --exclude --exclude-dir "
        "--color --colour --label --binary-files --devices --directories".split()
    ),
)
_RG = Options(
    "nNiISslLcvwxFeEgtTuHhqoaUPm0bAB",
    "egtTEmAB",
    frozenset(
        "--line-number --no-line-number --ignore-case --smart-case --case-sensitive "
        "--files-with-matches --files-without-match --count --count-matches --invert-match "
        "--word-regexp --line-regexp --fixed-strings --regexp --glob --iglob --type "
        "--type-not --hidden --no-ignore --no-ignore-vcs --no-ignore-dot --follow --files "
        "--max-count --max-depth --max-filesize --after-context --before-context --json "
        "--heading --no-heading --with-filename --no-filename --color --colors --sort "
        "--sortr --only-matching --quiet --text --pcre2 --multiline --encoding "
        "--null --column --vimgrep --stats --trim --unrestricted --binary".split()
    ),
)
_FIND = Options(
    "",
    "",
    frozenset(
        "-L -H -P -name -iname -path -ipath -wholename -iwholename -regex -iregex -type -xtype "
        "-maxdepth -mindepth -size -mtime -mmin -atime -amin -ctime -cmin -newer -empty "
        "-perm -user -group -uid -gid -links -inum -samefile -readable -writable "
        "-executable -print -print0 -printf -ls -prune -not -and -or -a -o -true -false "
        "-follow -depth -xdev -mount -nouser -nogroup -regextype -quit".split()
    ),
)
_FD = Options(
    "eEtHIuLiFsgapl0Sc",
    "eEtSc",
    frozenset(
        "--extension --exclude --type --hidden --no-ignore --no-ignore-vcs --unrestricted "
        "--follow --ignore-case --case-sensitive --fixed-strings --glob --full-path "
        "--absolute-path --list-details --print0 --max-depth --min-depth --exact-depth "
        "--size --changed-within --changed-before --color --max-results".split()
    ),
)
_AG = Options(
    "iSslLcvwQGgUufHnzaAB",
    "GgAB",
    frozenset(
        "--ignore-case --smart-case --case-sensitive --files-with-matches "
        "--files-without-matches --count --invert-match --word-regexp --literal "
        "--file-search-regex --hidden --unrestricted --follow --depth --ignore --ignore-dir "
        "--max-count --nocolor --color --nogroup --group --filename --nofilename "
        "--numbers --nonumbers --after --before --context --vimgrep --stats".split()
    ),
)
_ACK = Options(
    "ilLcvwQnhHfgsk",
    "g",
    frozenset(
        "--ignore-case --smart-case --files-with-matches --files-without-matches --count "
        "--invert-match --word-regexp --literal --type --ignore-dir --noignore-dir "
        "--follow --nofollow --color --nocolor --heading --noheading --with-filename "
        "--no-filename --max-count --after-context --before-context --context "
        "--sort-files --column --nopager".split()
    ),
)
_TREE = Options("adflLPIisDFJXCnhpug", "LPI", frozenset("--noreport --dirsfirst".split()))
_DU = Options("ahsckmbLxl0", "", frozenset("--all --human-readable --summarize --total".split()))
_LS = Options(
    "RlaAhtSr1FinpdsgGoQBUvXcuk",
    "",
    frozenset("--recursive --all --almost-all --human-readable --color --classify".split()),
)
_GIT_GREP = Options(
    "niIlLcvwEFPhHeAB",
    "eAB",
    frozenset(
        "--line-number --ignore-case --files-with-matches --files-without-match --count "
        "--invert-match --word-regexp --extended-regexp --fixed-strings --perl-regexp "
        "--cached --untracked --no-index --recurse-submodules --full-name --heading "
        "--break --and --or --not --all-match".split()
    ),
)

PROGRAMS = {
    **dict.fromkeys(("grep", "egrep", "fgrep", "rgrep"), _GREP),
    "rg": _RG,
    "find": _FIND,
    **dict.fromkeys(("fd", "fdfind"), _FD),
    "ag": _AG,
    "ack": _ACK,
    "tree": _TREE,
    "du": _DU,
    "ls": _LS,
}

_SHORT = re.compile(r"-[A-Za-z0-9]+")


def _short_reads(word: str, options: Options) -> bool:
    for at, letter in enumerate(word[1:], start=1):
        if letter not in options.short:
            return False
        if letter in options.valued and at < len(word) - 1:
            return True
    return True


def _reads(word: str, options: Options) -> bool:
    if word == "--":
        return True
    name = word.partition("=")[0]
    if name in options.long:
        return True
    return bool(_SHORT.fullmatch(word)) and _short_reads(word, options)


def _unread(program: str, args: list[str]) -> list[str]:
    if program == "git":
        at = args.index("grep") if "grep" in args else len(args)
        options, args = _GIT_GREP, args[at + 1 :]
    else:
        options = PROGRAMS.get(program)
    if options is None:
        return ["?"]
    # A pattern or a value starting with `-` reads as an option: it fails closed.
    return [a for a in args if a.startswith("-") and a != "-" and not _reads(a, options)]


def _outside(word: str, root: Path, home: Path | None) -> bool:
    if homes.unexpanded(word, home):
        return True
    try:
        found = (root / homes.expanded(word, home)).resolve()
    except (OSError, ValueError):
        return True
    return not found.is_relative_to(root.resolve())


def judged(line: str, searches, layout) -> str:
    """`read` when every option of every recursive search on the line is a
    listed read, `outside` when one that is not also names a path outside
    the project root, else `other`."""
    verdict = "read"
    for program, args in lines.programs(line):
        if not searches(program, args) or not _unread(program, args):
            continue
        words = [w.partition("=")[2] if w.startswith("-") else w for w in args]
        if any(_outside(w, layout.root, layout.home) for w in words if w):
            return "outside"
        verdict = "other"
    return verdict
