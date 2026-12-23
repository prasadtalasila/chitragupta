import json

import pytest

from chitragupta.core import config
from chitragupta.webapp._routes.draft_figure import MAX_BYTES
from tests.webapp._papers import FACTORY, OVERVIEW, SYNC, seed
from tests.webapp._tree import freeze, tree_state
from tests.webapp.conftest import AUTH

ROUTE = "/api/paper/figure"
PNG = b"\x89PNG\r\n\x1a\n"
NAME = f"{OVERVIEW}_artifacts/picture_000000.png"


def _get(client, image=NAME, citekey=OVERVIEW, **extra):
    params = {"citekey": citekey, "image": image, **extra}
    return client.get(ROUTE, params=params, headers=AUTH)


def _index(citekey, *images):
    records = [{"page": 1, "caption": None, "cite": "c", "image": name} for name in images]
    path = config.DOCLING_DIR / f"{citekey}.figures.json"
    path.write_text(json.dumps(records), encoding="utf-8")


def _image(name, body=PNG):
    path = config.DOCLING_DIR / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    return path


@pytest.fixture
def papers(isolated_config, monkeypatch):
    seed(monkeypatch, keys=(OVERVIEW, SYNC))
    _index(OVERVIEW, NAME, None)
    _image(NAME)
    return isolated_config


@pytest.mark.usefixtures("papers")
def test_an_image_the_index_names_is_served(client):
    answer = _get(client)
    assert answer.status_code == 200, answer.text
    assert answer.headers["content-type"] == "image/png"
    assert answer.content == PNG


@pytest.mark.usefixtures("papers")
def test_an_image_the_index_does_not_name_is_404(client):
    _image(f"{OVERVIEW}_artifacts/picture_000009.png")
    other = f"{SYNC}_artifacts/picture_000000.png"
    _image(other)
    _index(SYNC, other)
    assert _get(client, f"{OVERVIEW}_artifacts/picture_000009.png").status_code == 404
    assert _get(client, other).status_code == 404


@pytest.mark.usefixtures("papers")
def test_an_index_naming_a_file_outside_the_folder_is_403(client):
    _index(OVERVIEW, "../../config.toml")
    assert _get(client, "../../config.toml").status_code == 403


@pytest.mark.usefixtures("papers")
def test_a_link_that_leaves_the_folder_is_403(client, tmp_path):
    outside = tmp_path / "outside.png"
    outside.write_bytes(PNG)
    (config.DOCLING_DIR / NAME).unlink()
    (config.DOCLING_DIR / NAME).symlink_to(outside)
    assert _get(client).status_code == 403


@pytest.mark.usefixtures("papers")
@pytest.mark.parametrize("name", [f"{OVERVIEW}.md", f"{OVERVIEW}.txt"])
def test_a_named_file_that_is_not_an_image_is_refused(client, name):
    _image(name, b"words")
    _index(OVERVIEW, name)
    answer = _get(client, name)
    assert answer.status_code == 422
    assert "is not an image" in answer.json()["refusal"]["message"]


@pytest.mark.usefixtures("papers")
def test_a_missing_image_file_is_404(client):
    (config.DOCLING_DIR / NAME).unlink()
    answer = _get(client)
    assert answer.status_code == 404
    assert "corpus" not in answer.json()["refusal"]["message"]


@pytest.mark.usefixtures("papers")
def test_an_image_over_ten_megabytes_is_refused(client):
    _image(NAME, PNG + b"\0" * MAX_BYTES)
    answer = _get(client)
    assert answer.status_code == 422
    assert "larger than 10 MB" in answer.json()["refusal"]["message"]


@pytest.mark.usefixtures("papers")
@pytest.mark.parametrize("citekey", [SYNC, FACTORY])
def test_a_paper_with_no_index_or_no_ledger_row_is_404(client, citekey):
    assert _get(client, citekey=citekey).status_code == 404


@pytest.mark.usefixtures("papers")
def test_an_extra_parameter_is_refused(client):
    assert _get(client, write="1").status_code == 422


@pytest.mark.usefixtures("papers")
def test_no_token_is_refused(client):
    params = {"citekey": OVERVIEW, "image": NAME}
    assert client.get(ROUTE, params=params).status_code == 401


def test_serving_an_image_changes_nothing(client, papers, tmp_path):
    freeze(tmp_path)
    before = tree_state(tmp_path)
    assert _get(client).status_code == 200
    assert tree_state(tmp_path) == before
