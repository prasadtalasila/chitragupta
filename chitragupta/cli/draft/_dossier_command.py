"""One `dossier` command as `_dossier_run` runs it, kept beside the lines it prints."""

import argparse
import functools
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from typing import Any

from chitragupta.cli.draft._dossier_lines import Line, stdout_of
from chitragupta.core import results
from chitragupta.core.refusals import Refusal

ERROR = ("[error] ", "stderr")
BARE = ("", "stderr")


@dataclass(frozen=True)
class Command:
    """`call` names its builder as a module global, not `self.build`: the tests that plant a refusal
    replace that global. A command catches only the refusals it lists, so one it cannot raise still
    propagates.
    """

    build: Callable[..., Mapping[str, Any]]
    call: Callable[[argparse.Namespace], Mapping[str, Any]]
    lines: Callable[[Any], Iterator[Line]]
    refusals: Mapping[type[Refusal], tuple[str, str]]

    @property
    def hidden(self) -> tuple[str, ...]:
        return results.unprinted(self.build)

    @property
    def render(self) -> Callable[[Any], str]:
        """What a payload prints on stdout, typed as `lines` is."""

        @functools.wraps(self.lines)
        def render_text(payload: Any) -> str:
            return stdout_of(self.lines(payload))

        return render_text


def joined(*groups: Mapping[str, Command]) -> dict[str, Command]:
    commands: dict[str, Command] = {}
    for group in groups:
        repeated = sorted(commands.keys() & group.keys())
        if repeated:
            raise RuntimeError(f"two records for one dossier command: {', '.join(repeated)}")
        commands.update(group)
    return commands
