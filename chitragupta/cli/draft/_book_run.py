"""The book track's split modes (`spec`, `unit`, `registry`), run through
`cli/_run.py`: what each prints as its events arrive, then its payload."""

import argparse
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from chitragupta.cli.draft import _dossier_lines
from chitragupta.core.refusals import Refusal

LineSource = Callable[[Any], Iterator[_dossier_lines.Line]]


@dataclass(frozen=True)
class Mode:
    """`lines` (stdout only) print after the build returns, `progress` as each event
    arrives; a mode catches only the refusals its table prints."""

    build: Callable[[argparse.Namespace], Mapping[str, Any]]
    lines: LineSource
    refusals: Mapping[type[Refusal], tuple[str, str]]
    progress: Mapping[str, LineSource] = field(default_factory=dict)
    not_yet_printed: tuple[str, ...] = ()


def _writer(lines: LineSource) -> Callable[[Any], None]:
    return lambda event: _dossier_lines.write(lines(event))


def run(verb: str, mode: Mode, args: argparse.Namespace) -> int:
    from chitragupta.cli._run import run as run_payload

    return run_payload(
        verb,
        lambda: mode.build(args),
        lambda payload: _dossier_lines.stdout_of(mode.lines(payload)),
        as_json=getattr(args, "json", False),
        refusals=mode.refusals,
        json_options={"sort_keys": True},
        catch=tuple(mode.refusals),
        not_yet_printed=mode.not_yet_printed,
        progress={kind: _writer(lines) for kind, lines in mode.progress.items()},
    )
