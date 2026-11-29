import pytest

INDEX = '<!doctype html>\n<meta charset="utf-8">\n<title>t</title>\n<div id="app"></div>\n'


def make_app_dir(directory):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "index.html").write_text(INDEX, encoding="utf-8")
    return directory


@pytest.fixture
def app_dir(tmp_path):
    return make_app_dir(tmp_path / "app")
