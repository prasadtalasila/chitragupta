import re
import tomllib

from tests.conftest import REPO_ROOT


def test_the_webapp_needs_no_extra():
    project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    names = {re.split(r"[<>=\[ ]", dependency)[0] for dependency in project["dependencies"]}
    assert {"fastapi", "uvicorn"} <= names
    assert project["optional-dependencies"]["webapp"] == []
