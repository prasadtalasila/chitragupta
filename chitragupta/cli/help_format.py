"""Click-style `--help` for every command in this package (#1230). Standard library only: `draft
gate` must run on a bare interpreter.
"""

import argparse
import shutil
import sys
import textwrap
from collections.abc import Callable

USAGE = "%(prog)s [OPTIONS] COMMAND [ARGS]..."
CHOICES_COLUMN = 40
WRAP = {"break_on_hyphens": False, "break_long_words": False}


def truncate(text: str, limit: int) -> str:
    """The whole line if it fits, else its first ` -- ` clause, else a word cut marked `...`. No
    sentence cuts: `e.g.` and `vs.` would end one.
    """
    text = text.strip()
    if len(text) <= limit:
        out = text.rstrip(".")
    elif 0 < text.find(" -- ") <= limit:
        out = text[: text.find(" -- ")]
    else:
        head = text[: limit - 3]
        word = head.rsplit(" ", 1)[0]
        out = (word if len(word) >= len(head) // 2 else head).rstrip(",:;. ") + "..."
    return out[:1].upper() + out[1:]


def commands_block(rows: list[tuple[str, str]], width: int) -> str:
    """A name's leading spaces nest it under the row above. Help keeps at least 45 columns, so a
    narrow terminal still gets a readable line.
    """
    widest = max(len(name) for name, _ in rows)
    limit = max(width - 6 - widest, 45)
    return "\n".join(f"  {name.ljust(widest)}  {truncate(text, limit)}" for name, text in rows)


def parser_kwargs() -> dict:
    """`suggest_on_error` raises TypeError before 3.14, and 3.12/3.13 are supported."""
    if sys.version_info >= (3, 14):
        return {"suggest_on_error": True}
    return {}


class ClickFormatter(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None) -> None:
        # argparse passes prefix="" when it computes a subcommand's prog from this usage; only the
        # printed form gets the label.
        super().add_usage(usage, actions, groups, "Usage: " if prefix is None else prefix)

    def _format_usage(self, usage, actions, groups, prefix) -> str:
        if usage is None:
            usage = " ".join(["%(prog)s", *_usage_parts(actions)])
        return super()._format_usage(usage, actions, groups, prefix)

    def _get_default_metavar_for_positional(self, action) -> str:
        return action.dest.upper()

    def _metavar_formatter(self, action, default_metavar) -> Callable[[int], tuple]:
        if action.metavar is not None or not _lists_choices(action):
            return super()._metavar_formatter(action, default_metavar)
        shown = _inline_choices(action) or default_metavar
        return lambda size: (shown,) * size

    def _split_lines(self, text, width) -> list[str]:
        """Never breaks inside a hyphenated token, a flag or a stage list."""
        return textwrap.wrap(self._whitespace_matcher.sub(" ", text).strip(), width, **WRAP)

    def _expand_help(self, action) -> str:
        """Not capitalised when the line opens with something the reader would type, whose case is
        part of its value.
        """
        text = super()._expand_help(action)
        if _lists_choices(action) and _inline_choices(action) is None:
            text += f" (one of: {', '.join(map(str, action.choices))})"
        first = text.split(" ", 1)[0]
        word = first.replace("-", "").replace("'", "").replace("(", "").replace(")", "")
        if not word.isalpha() or first in (action.choices or ()):
            return text
        return text[:1].upper() + text[1:]

    def _fill_text(self, text, width, indent) -> str:
        """Prose is reflowed; a line opening with `$ ` is a command to copy and keeps its own
        line.
        """
        pad = indent + "  "
        blocks: list[list[str]] = []
        for line in text.split("\n"):
            command = line.lstrip().startswith("$ ")
            if command or not blocks or blocks[-1][0].lstrip().startswith("$ "):
                blocks.append([line])
            else:
                blocks[-1].append(line)
        return "\n".join(
            pad + block[0].strip()
            if block[0].lstrip().startswith("$ ")
            else textwrap.fill(
                " ".join(" ".join(block).split()),
                width,
                initial_indent=pad,
                subsequent_indent=pad,
                **WRAP,
            )
            for block in blocks
        )


def _wrap(text: str, indent: int) -> str:
    pad = " " * indent
    width = shutil.get_terminal_size().columns - 2
    return textwrap.fill(text, width, initial_indent=pad, subsequent_indent=pad, **WRAP)


def _lists_choices(action) -> bool:
    return action.choices is not None and not isinstance(action, argparse._SubParsersAction)


def _inline_choices(action) -> str | None:
    if action.metavar is not None or not action.option_strings or not _lists_choices(action):
        return None
    names = f"[{'|'.join(map(str, action.choices))}]"
    return names if len(names) <= CHOICES_COLUMN else None


def _usage_parts(actions) -> list[str]:
    options = any(a.option_strings and a.help != argparse.SUPPRESS for a in actions)
    parts = ["[OPTIONS]"] if options else []
    for action in actions:
        if isinstance(action, argparse._SubParsersAction):
            parts.append("COMMAND [ARGS]...")
        elif not action.option_strings and action.help != argparse.SUPPRESS:
            parts.append(_positional_usage(action))
    return parts


def _positional_usage(action) -> str:
    name = action.metavar if isinstance(action.metavar, str) else action.dest.upper()
    if action.nargs == "?":
        return f"[{name}]"
    if action.nargs == "*":
        return f"[{name}]..."
    if action.nargs == "+":
        return f"{name}..."
    if isinstance(action.nargs, int):
        return " ".join([name] * action.nargs)
    return name


class _CommandsAction(argparse._SubParsersAction):
    """Kept out of `description` itself, which the parameter schemas copy."""

    def add_parser(self, name, **kwargs) -> argparse.ArgumentParser:
        text = kwargs.get("help")
        if text and text != argparse.SUPPRESS and "description" not in kwargs:
            text = text[:1].upper() + text[1:]
            kwargs["summary"] = text if text[-1] in ".?!" else text + "."
        return super().add_parser(name, **kwargs)


class ClickParser(argparse.ArgumentParser):
    """The parser every command in this package is built from; subcommand parsers inherit it.
    `command_rows` stands in for a dispatcher, which has no subcommand group to read.
    """

    def __init__(
        self,
        *args,
        command_rows: list[tuple[str, str]] | None = None,
        command_hint: str | None = None,
        summary: str | None = None,
        **kwargs,
    ) -> None:
        kwargs.setdefault("formatter_class", ClickFormatter)
        add_help = kwargs.pop("add_help", True)
        for key, value in parser_kwargs().items():
            kwargs.setdefault(key, value)
        super().__init__(*args, add_help=False, **kwargs)
        self.command_rows = command_rows
        self.command_hint = command_hint
        self.summary = summary
        self._optionals.title = "Options"
        self._positionals.title = "Arguments"
        if add_help:
            self.add_argument("-h", "--help", action="help", help="Show this message and exit.")

    def add_subparsers(self, **kwargs) -> argparse._SubParsersAction:
        kwargs.setdefault("action", _CommandsAction)
        kwargs.setdefault("metavar", "COMMAND")
        kwargs.setdefault("help", argparse.SUPPRESS)
        return super().add_subparsers(**kwargs)

    def _rows(self) -> list[tuple[str, str]]:
        if self.command_rows is not None:
            return self.command_rows
        groups = [a for a in self._actions if isinstance(a, argparse._SubParsersAction)]
        return [(c.dest, c.help or "") for g in groups for c in g._choices_actions]

    def format_help(self) -> str:
        description, epilog = self.description, self.epilog
        self.description = description or self.summary
        rows = self._rows()
        self.epilog = None if rows else epilog
        try:
            body = super().format_help()
        finally:
            self.description, self.epilog = description, epilog
        if not rows:
            return body
        block = commands_block(rows, shutil.get_terminal_size().columns)
        hint = self.command_hint or f"Run '{self.prog} COMMAND --help' for a command's flags."
        out = f"{body}\nCommands:\n{block}\n\n{_wrap(hint, 2)}\n"
        if epilog:
            formatter = self._get_formatter()
            formatter.add_text(epilog)
            out += f"\n{formatter.format_help()}"
        return out


def dispatcher_parser(
    prog: str,
    description: str,
    rows: list[tuple[str, str]],
    dest: str,
    choices: list[str] | None = None,
    hint: str | None = None,
) -> argparse.ArgumentParser:
    """REMAINDER, so a command can take its own `-h`/`--help` and this parser never sees it."""
    parser = ClickParser(
        prog=prog,
        description=description,
        usage=USAGE,
        command_rows=rows,
        command_hint=hint,
    )
    parser.add_argument(
        dest,
        choices=choices if choices is not None else [name for name, _ in rows],
        nargs="?",
        metavar="COMMAND",
        help=argparse.SUPPRESS,
    )
    parser.add_argument("rest", nargs=argparse.REMAINDER, help=argparse.SUPPRESS)
    return parser


def verb_main(build_parser, verbs) -> Callable[..., int]:
    """The `main` of a layer whose verb modules each have a `run`."""

    def main(argv: list[str] | None = None) -> int:
        args = build_parser().parse_args(argv)
        from chitragupta.cli._run import notices

        with notices():
            return verbs[args.verb].run(args)

    return main
