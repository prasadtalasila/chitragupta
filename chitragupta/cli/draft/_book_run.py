"""The book track's split modes (`spec`, `unit`, `registry`): build in the
core, then print here, one `(stream, text)` write per old `print`."""

import argparse
import json
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from chitragupta.cli.draft import _dossier_lines
from chitragupta.core import events
from chitragupta.core.refusals import Refusal

LineSource = Callable[[Any], Iterator[_dossier_lines.Line]]


@dataclass(frozen=True)
class Mode:
    """One mode: its build from the parse, the lines printed after it
    returns, the lines each of its events prints as it arrives, and the
    refusals it prints (and so catches) itself."""

    build: Callable[[argparse.Namespace], Mapping[str, Any]]
    lines: LineSource
    refusals: Mapping[type[Refusal], tuple[str, str]]
    progress: Mapping[str, LineSource] = field(default_factory=dict)
    not_yet_printed: tuple[str, ...] = ()

    @property
    def catch(self) -> tuple[type[Refusal], ...]:
        return tuple(self.refusals)


def run(verb: str, mode: Mode, args: argparse.Namespace) -> int:
    from chitragupta.cli._run import print_refusal, printed, render_event
    from chitragupta.core.verdicts import exit_code

    as_json = getattr(args, "json", False)

    def show(event: events.Event) -> None:
        lines = mode.progress.get(str(event.get("kind")))
        if lines is None:
            render_event(event, as_json=as_json)
        else:
            _dossier_lines.write(lines(event))

    with events.sink(show):
        try:
            payload = mode.build(args)
        except mode.catch as exc:
            return print_refusal(exc, mode.refusals)
    if as_json:
        print(json.dumps(printed(payload, mode.not_yet_printed), indent=2, sort_keys=True))
    else:
        _dossier_lines.write(mode.lines(payload))
    return exit_code(verb, payload)
