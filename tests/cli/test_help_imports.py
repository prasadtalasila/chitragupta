import json

from tests.conftest import run_python

PROBE = (
    "import contextlib, io, json, sys\n"
    "{prelude}"
    "from chitragupta.__main__ import main\n"
    "with contextlib.redirect_stdout(io.StringIO()), contextlib.suppress(SystemExit):\n"
    "    main(['--help'])\n"
    "sys.stdout.write(json.dumps(sorted(sys.modules)))\n"
)

LOADED_BY_HELP = {
    "chitragupta",
    "chitragupta.__main__",
    "chitragupta.cli",
    "chitragupta.cli.front",
    "chitragupta.cli.main",
    "chitragupta.cli.command_help",
    "chitragupta.cli.help_format",
    "chitragupta.core",
    "chitragupta.core.progname",
    "chitragupta.core.version",
}


def own_modules_loaded_by_help(prelude=""):
    result = run_python("-c", PROBE.format(prelude=prelude), check=True)
    loaded = json.loads(result.stdout)
    return {name for name in loaded if name == "chitragupta" or name.startswith("chitragupta.")}


def test_chitragupta_help_loads_exactly_the_listed_modules():
    assert own_modules_loaded_by_help() == LOADED_BY_HELP


def test_the_probe_sees_one_more_module_when_one_is_loaded():
    loaded = own_modules_loaded_by_help("import chitragupta.cli.corpus\n")
    assert loaded - LOADED_BY_HELP == {"chitragupta.cli.corpus"}
