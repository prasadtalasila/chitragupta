"""The one place a missing project or a refused setting becomes a line and an exit code, not a
traceback."""

import importlib
import sys
from collections.abc import Callable, Sequence

from chitragupta.core.config_load import ConfigValueError, NoProjectError

EXIT_NO_PROJECT = 2
# `draft gate` could not check anything: the code `citation_gate_hook.py`
# blocks on as "not a bad citekey". Pinned to `ledger_refusals.EXIT_UNREADABLE`
# in tests/cli/test_entry.py.
EXIT_GATE_COULD_NOT_RUN = 3


def exit_code(layer: str, args: Sequence[str]) -> int:
    gate = layer == "draft" and list(args[:1]) == ["gate"]
    return EXIT_GATE_COULD_NOT_RUN if gate else EXIT_NO_PROJECT


def guarded(layer: str, args: Sequence[str], run: Callable[[], int]) -> int:
    try:
        return run()
    except NoProjectError as exc:
        from chitragupta.cli import _run

        _run.print_no_project(exc)
        return exit_code(layer, args)
    except ConfigValueError as exc:
        from chitragupta.cli import _run

        _run.print_no_project(exc)
        return 1


def launcher(module: str, layer: str, attr: str = "main") -> Callable[..., int]:
    """The `main` of a `python -m chitragupta.<layer>` shim, which must stay
    importable without a project: a layer reads `config.toml` when it is
    imported, so the import happens inside the guard, on the first call."""

    def main(*args: object, **options: object) -> int:
        argv = args[0] if args and args[0] is not None else sys.argv[1:]
        return guarded(
            layer,
            argv,  # type: ignore[arg-type]
            lambda: getattr(importlib.import_module(module), attr)(*args, **options),
        )

    return main
