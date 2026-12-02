"""How `decide` reads a command line: the plain-line test, the programs in
command position, the chitragupta invocations, and entry matching."""

import re
import shlex

from chitragupta.core.policy import rows

ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")

_LINE_BREAKS = frozenset("\r\n\0")
_UNQUOTED = frozenset(";&|<>()`$*?[]{}")
_WORD_START = frozenset("#~")
_IN_DOUBLE = frozenset("$`")

# Loose reading for the deny rules: any shell separator ends a command,
# and quotes are dropped so `chitra''gupta` reads as the shell runs it.
_SEPARATOR = re.compile(r"\|\||&&|\$\(|[;&|()`\r\n]")
_QUOTES = str.maketrans("", "", "'\"")

_PREFIXES = frozenset(
    {"env", "sudo", "doas", "nohup", "time", "exec", "command", "builtin", "nice", "timeout"}
    | {"xargs", "eval", "stdbuf"}
)
_VALUED = frozenset({"-u", "-C", "-n", "-g", "-s", "-k", "-S", "-I"})
_SHELLS = frozenset({"sh", "bash", "zsh", "dash", "ksh"})
_SHELL_COMMAND = re.compile(r"-\w*c\w*")
_MODULE = re.compile(r"-\w*m(chitragupta\S*)?")
_INVOKERS = frozenset({"chitragupta", "cg"})
# Module parts that hold no verb: `-m chitragupta.cli.__main__ corpus sync`
# is `corpus sync`.
_PASS_THROUGH = frozenset({"__main__", "main", "cli", "core"})
_ESCAPE = re.compile(r"\\(.?)")
_STRIPPED = str.maketrans("", "", "'\"\\")

_LONGEST = max(len(words) for words in rows.ENTRIES)


def _metachar(line: str) -> bool:
    quote, start = None, True
    chars = iter(line)
    for char in chars:
        if quote == "'":
            quote = None if char == "'" else quote
        elif char == "\\":
            next(chars, None)
        elif quote == '"':
            if char in _IN_DOUBLE:
                return True
            quote = None if char == '"' else quote
        elif char in "'\"":
            quote = char
        elif char in _UNQUOTED or (start and char in _WORD_START):
            return True
        start = quote is None and char in " \t"
    return False


def plain(line: str) -> tuple[str, ...] | None:
    """The words of one plain command, or None: no operator, substitution,
    redirect, expansion, newline or leading environment assignment."""
    if _LINE_BREAKS & set(line) or _metachar(line):
        return None
    try:
        words = shlex.split(line)
    except ValueError:
        return None
    if not words or ASSIGNMENT.match(words[0]):
        return None
    return tuple(words)


def spellings(line: str) -> list[str]:
    """The line, and as the shell would read its quotes and escapes."""
    found = [line, line.translate(_STRIPPED)]
    try:
        found.append(" ".join(shlex.split(line)))
    except ValueError:
        pass
    return found


def _unescaped(word: str) -> str:
    return _ESCAPE.sub(r"\1", word)


def _commands(line: str) -> list[list[str]]:
    parts = (part.translate(_QUOTES).split() for part in _SEPARATOR.split(line))
    return [words for words in parts if words]


# For the deny rules only: a backslash is read both as a shell escape and
# as a Windows path separator, so `..\tools\curl` and `c\url` both name curl.
def names(word: str) -> tuple[str, ...]:
    found: list[str] = []
    for path in (_unescaped(word), word.replace("\\", "/")):
        program = path.rsplit("/", 1)[-1].lower().removesuffix(".exe")
        if program not in found:
            found.append(program)
    return tuple(found)


# `words` stay raw for `names`; every option, flag and assignment test reads
# the unescaped word, so `\-c` and `\-u` are seen as the shell sees them.
def _skip_options(words: list[str], at: int) -> int:
    while at < len(words):
        option = _unescaped(words[at])
        if not (option.startswith("-") or ASSIGNMENT.match(option)):
            break
        at += 2 if option in _VALUED else 1
    return at


def _shell_flag(words: list[str], at: int) -> int | None:
    return next(
        (i for i in range(at + 1, len(words)) if _SHELL_COMMAND.fullmatch(_unescaped(words[i]))),
        None,
    )


def _head(words: list[str]) -> list[str]:
    at = 0
    while at < len(words):
        program = set(names(words[at]))
        if ASSIGNMENT.match(_unescaped(words[at])):
            at += 1
        elif program & _PREFIXES:
            at = _skip_options(words, at + 1) + ("timeout" in program)
        elif program & _SHELLS and (flag := _shell_flag(words, at)) is not None:
            words, at = words[flag + 1 :], 0
        else:
            return words[at:]
    return []


def programs(line: str) -> list[tuple[str, list[str]]]:
    """Each command's program and arguments, through `sh -c` and `env`."""
    found = []
    for words in _commands(line):
        head = _head(words)
        args = [_unescaped(word) for word in head[1:]]
        found += [(program, args) for program in names(head[0])] if head else []
    return found


def invocations(line: str) -> list[list[str]]:
    """The words after each chitragupta invocation, read loosely, a module's
    parts after `chitragupta` first: `-m chitragupta.corpus sync` gives
    `corpus sync`."""
    found = []
    for raw in _commands(line):
        words = [_unescaped(word) for word in raw]
        at = 0
        while at < len(words):
            matched = _MODULE.fullmatch(words[at])
            if _INVOKERS.intersection(names(raw[at])):
                found.append(words[at + 1 :])
            elif matched:
                module = matched.group(1) or "".join(words[at + 1 : at + 2])
                at += 0 if matched.group(1) else 1
                parts = module.lower().split(".")
                if parts[0] == "chitragupta":
                    verbs = [part for part in parts[1:] if part not in _PASS_THROUGH]
                    found.append(verbs + words[at + 1 :])
            at += 1
    return found


def abbreviates(word: str, option: str) -> bool:
    """Whether argparse could read `word` as `option`: a prefix from `--` and
    one letter, alone or before `=`."""
    head = word.partition("=")[0]
    return len(head) >= 3 and head.startswith("--") and option.startswith(head)


def entry(words: tuple[str, ...]) -> tuple[str, ...] | None:
    for size in range(min(len(words), _LONGEST), 2, -1):
        if words[:size] in rows.ENTRIES:
            return words[:size]
    return None
