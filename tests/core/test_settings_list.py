import json
import textwrap

import pytest

from chitragupta.core import settings
from chitragupta.core.refusals import Refusal
from tests.conftest import run_python

LEGACY = {("BIB_COLLECTIONS_FIELD", "bib", "collections_field")}

RECORD = textwrap.dedent(
    """
    import importlib, json
    from chitragupta.core import config_load
    seen = []
    real = config_load._raw_setting
    def record(env, path):
        seen.append([env, *path])
        return real(env, path)
    config_load._raw_setting = record
    from chitragupta.core import config
    print(json.dumps(seen))
    """
)

SNAPSHOT = textwrap.dedent(
    """
    import json
    from chitragupta.core import config
    print(json.dumps({k: repr(v) for k, v in sorted(vars(config).items())
                      if k.isupper() and k != "CONFIG_PATH"}))
    """
)


def probe(script, tmp_path, text):
    path = tmp_path / "candidate.toml"
    path.write_text(text, encoding="utf-8")
    env = {"CONFIG_PATH": str(path), "PATH": "", "HOME": str(tmp_path)}
    result = run_python("-c", script, env=env, check=True)
    return json.loads(result.stdout)


def toml_value(value):
    if value is None:
        return '"off"'
    return json.dumps(value)


def test_the_list_holds_exactly_the_settings_the_loader_reads(tmp_path):
    read = {tuple(entry) for entry in probe(RECORD, tmp_path, "")}
    assert read - LEGACY == {(s.env, s.table, s.key) for s in settings.SETTINGS}


def test_writing_every_default_loads_the_same_configuration(tmp_path):
    tables = {}
    for s in settings.SETTINGS:
        tables.setdefault(s.table, []).append(f"{s.key} = {toml_value(s.default)}")
    text = "".join(f"[{t}]\n" + "\n".join(lines) + "\n" for t, lines in tables.items())
    assert probe(SNAPSHOT, tmp_path, text) == probe(SNAPSHOT, tmp_path, "")


def test_choices_match_the_loader():
    from chitragupta.core import config

    assert settings.by_name("parser.backend").choices == config.PARSER_BACKENDS
    assert settings.by_name("parser.start_method").choices == config.PARSER_START_METHODS
    assert settings.by_name("logging.level").choices == config.LOG_LEVELS


def test_guided_settings_are_the_five_of_the_design():
    assert [s.name for s in settings.SETTINGS if s.guided] == [
        "bib.path",
        "content.dir",
        "author.id",
        "style.language",
        "parser.backend",
    ]


def test_every_setting_has_one_line_of_help_and_a_unique_name():
    assert all(s.help and "\n" not in s.help for s in settings.SETTINGS)
    assert len({s.name for s in settings.SETTINGS}) == len(settings.SETTINGS)


def test_an_unknown_name_is_refused():
    with pytest.raises(Refusal, match="parser.nothing"):
        settings.by_name("parser.nothing")


def test_importing_the_list_does_not_load_configuration():
    script = (
        "import sys, chitragupta.core.settings; print('chitragupta.core.config' in sys.modules)"
    )
    assert run_python("-c", script, check=True).stdout.strip() == "False"


def test_finding_the_project_does_not_load_configuration():
    script = (
        "import sys\n"
        "from chitragupta.core import project_root\n"
        "project_root.discover_project_root()\n"
        "print('chitragupta.core.config' in sys.modules)"
    )
    assert run_python("-c", script, check=True).stdout.strip() == "False"
