import os

import pytest

from chitragupta.webapp._routes import draft_figure
from tests.webapp.authored import HEADERS, SURVEY

FIGURE = "/api/draft/figure"
FOLDER = "content/drafts/dt-overview"
PNG = b"\x89PNG\r\n\x1a\n"


def _get(client, path, draft=SURVEY, **extra):
    return client.get(FIGURE, params={"draft": draft, "path": path, **extra}, headers=HEADERS)


@pytest.fixture
def figures(project):
    folder = project / FOLDER / "figures"
    folder.mkdir()
    (folder / "loop.png").write_bytes(PNG)
    (folder / "loop.txt").write_text("+--+\n|  |\n+--+\n", encoding="utf-8")
    (folder / "loop.tex").write_text("\\begin{tikzpicture}\\end{tikzpicture}\n", "utf-8")
    return folder


@pytest.mark.parametrize(
    "name, media",
    [("loop.png", "image/png"), ("loop.txt", "text/plain; charset=utf-8")],
)
def test_an_image_beside_the_draft_is_served_as_its_type(figures, client, name, media):
    answer = _get(client, f"figures/{name}")
    assert answer.status_code == 200, answer.text
    assert answer.headers["content-type"] == media
    assert answer.content == (figures / name).read_bytes()


def test_each_image_suffix_has_its_type():
    assert draft_figure.MEDIA[".jpg"] == draft_figure.MEDIA[".jpeg"] == "image/jpeg"
    assert draft_figure.MEDIA[".svg"] == "image/svg+xml"


@pytest.mark.parametrize("name", ["figures/loop.tex", "survey.md", "figures/loop.pdf"])
def test_a_file_that_is_not_an_image_or_a_twin_is_refused(figures, client, name):
    answer = _get(client, name)
    assert answer.status_code == 422
    assert "is not a figure" in answer.json()["refusal"]["message"]


def test_an_absent_figure_is_404(figures, client):
    assert _get(client, "figures/gone.png").status_code == 404


def test_a_figure_over_ten_megabytes_is_refused(figures, client):
    (figures / "big.png").write_bytes(PNG + b"\0" * draft_figure.MAX_BYTES)
    answer = _get(client, "figures/big.png")
    assert answer.status_code == 422
    assert "larger than 10 MB" in answer.json()["refusal"]["message"]


@pytest.mark.parametrize(
    "path", ["../../../config.toml", "../../dossiers/dt-overview/survey/scope.md", "/etc/x.png"]
)
def test_a_path_outside_the_drafts_folder_is_refused(figures, client, path):
    assert _get(client, path).status_code == 403


def test_a_symlinked_figure_is_refused_even_inside_the_folder(figures, client):
    os.symlink(figures / "loop.png", figures / "alias.png")
    assert _get(client, "figures/alias.png").status_code == 403


@pytest.mark.parametrize("draft", ["papers/a.md", "config.toml"])
def test_only_a_drafts_figure_is_served(figures, client, draft):
    assert _get(client, "figures/loop.png", draft).status_code == 422


def test_a_parameter_the_route_does_not_take_is_refused(figures, client):
    assert _get(client, "figures/loop.png", write="1").status_code == 422
