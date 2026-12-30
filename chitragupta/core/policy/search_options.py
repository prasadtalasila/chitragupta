"""Which options leave a recursive search a read: an allowlist, since `find -delete`, `fd -x` and
`rg --pre` run a program or write a file, and an unlisted option may too. An abbreviated long option
is not matched, so it is not a read.

`git grep` and `ack` are never reads: a repository's `.git/config` and an `.ackrc` can set a pager
or options the line does not show.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core.policy import homes, lines, spelling
from chitragupta.core.policy.line_reader import read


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
_TREE = Options("adflLPIisDFJXCnhpug", "LPI", frozenset("--noreport --dirsfirst".split()))
_DU = Options("ahsckmbLxl0", "", frozenset("--all --human-readable --summarize --total".split()))
_LS = Options(
    "RlaAhtSr1FinpdsgGoQBUvXcuk",
    "",
    frozenset("--recursive --all --almost-all --human-readable --color --classify".split()),
)
PROGRAMS = {
    **dict.fromkeys(("grep", "egrep", "fgrep", "rgrep"), _GREP),
    "rg": _RG,
    "find": _FIND,
    **dict.fromkeys(("fd", "fdfind"), _FD),
    "ag": _AG,
    "tree": _TREE,
    "du": _DU,
    "ls": _LS,
}

# `UNREAD` programs are never reads, and neither is a line naming a `_STEERING` variable: both take
# options or a pager the line does not show.
UNREAD = frozenset({"git", "ack"})
_SHORT = re.compile(r"-[A-Za-z0-9]+")
_STEERING = re.compile(
    r"ripgrep_config_path|ack_options|ackrc|grep_options|grep_colou?rs|\bfd_|\bgit_|pager"
    r"|lessopen"
)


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


def _unread(program: str, args: Sequence[str]) -> list[str]:
    if program in UNREAD:
        return ["?"]
    options = PROGRAMS[program]
    # A pattern or a value starting with `-` reads as an option: it fails closed.
    return [a for a in args if a.startswith("-") and a != "-" and not _reads(a, options)]


def _steered(line: str) -> bool:
    for text in read(line).spellings:
        if _STEERING.search(text.casefold()) or any(map(lines.ASSIGNMENT.match, text.split())):
            return True
    return False


def _outside(word: str, root: Path, home: Path | None, base: Path) -> bool:
    if homes.unexpanded(word, home):
        return True
    try:
        found = (base / homes.expanded(word, home)).resolve()
    except (OSError, ValueError):
        return True
    return not found.is_relative_to(root.resolve())


def judged(line: str, searches, layout) -> str:
    """`outside` when an unlisted option's search also names a path outside the project root, else
    `other`.
    """
    found = [(program, args) for program, args in read(line).programs if searches(program, args)]
    if not _steered(line) and not any(_unread(program, args) for program, args in found):
        return "read"
    values = [w.partition("=")[2] for text in read(line).spellings for w in text.split()]
    words = [w.partition("=")[2] if w.startswith("-") else w for _, args in found for w in args]
    if any(_outside(w, layout.root, layout.home, layout.base) for w in (*values, *words) if w):
        return "outside"
    return "other"


_SEARCHES = frozenset({"rg", "grep", "egrep", "fgrep"})
# To cmd.exe a single quote is a letter, so a separator inside one is real, and `%x%` or `!x!` may
# hold a quote that ends the string it is in.
_CMD_READS = re.compile(r"[%!]|'[^']*[;&|<>()^][^']*'")
_PATTERN_FILE = re.compile(r"-[A-Za-z0-9]*f|--file(?:=|$)")


def only_searches(line: str, layout) -> bool:
    """True only when every shell reads the line as one search of the project, its output perhaps
    trailed by a filter: then no word of it is a command, whatever the pattern holds. A search
    behind a wrapper, with an option that may run a program, or of a path outside is not one.
    """
    words = lines._spelled(spelling.untrailed(line) or line)
    if not words or words[0] not in _SEARCHES or _CMD_READS.search(line) or _steered(line):
        return False
    args = words[1:]
    if _unread(words[0], args) or any(map(_PATTERN_FILE.match, args)):
        return False
    paths = [word.partition("=")[2] if word.startswith("-") else word for word in args]
    return not any(_outside(w, layout.root, layout.home, layout.base) for w in paths if w)
