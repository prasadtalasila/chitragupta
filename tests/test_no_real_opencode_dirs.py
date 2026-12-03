import os
from pathlib import Path

from tests.conftest import OPENCODE_VARIABLES, OPENCODE_XDG


def test_every_test_has_its_own_xdg_directories(tmp_path_factory):
    base = tmp_path_factory.getbasetemp().resolve()
    for name in OPENCODE_XDG:
        assert Path(os.environ[name]).resolve().is_relative_to(base), name


def test_no_test_names_an_opencode_config_of_the_persons():
    assert [name for name in OPENCODE_VARIABLES if name in os.environ] == []
