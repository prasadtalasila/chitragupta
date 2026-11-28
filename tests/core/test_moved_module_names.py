import json

from tests.conftest import run_python

PROBE = """
import inspect
import json
import sys

from chitragupta import hook_launchers, launcher_configs

try:
    from chitragupta import nothing
except ImportError:
    missing = True
else:
    missing = False

print(json.dumps({
    name: {
        "one_object": sys.modules[module.__name__] is module,
        "defines_faults": module.faults.__module__ == module.__name__,
        "faults": list(inspect.signature(module.faults).parameters)[:1],
    }
    for name, module in (("hook_launchers", hook_launchers), ("launcher_configs", launcher_configs))
} | {"nothing_raises": missing}))
"""


def test_the_import_names_shipped_hooks_use_still_resolve_to_one_module():
    result = run_python("-c", PROBE)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "hook_launchers": {
            "one_object": True,
            "defines_faults": True,
            "faults": ["settings_path"],
        },
        "launcher_configs": {
            "one_object": True,
            "defines_faults": True,
            "faults": ["root"],
        },
        "nothing_raises": True,
    }


def test_the_installer_probe_runs_as_shipped(tmp_path):
    probe = (
        "import sys\nfrom pathlib import Path\n\nfrom chitragupta import hook_launchers\n\n"
        'sys.stdout.write("\\n".join(hook_launchers.faults(Path(sys.argv[1]))))'
    )
    result = run_python("-c", probe, str(tmp_path / "settings.json"))
    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
