import pytest

from chitragupta.core import config
from chitragupta.core.corpus.paper_pdf import GONE, NO_PDF
from chitragupta.core.draft.paper_passages import passage_digest
from tests._ledger_items import plant_sidecar
from tests.webapp._papers import ANOMALY, LONG, OVERVIEW, SAMPLE_FILES, seed
from tests.webapp._tree import freeze, tree_state
from tests.webapp.conftest import AUTH

BYTES_ROUTE = "/api/paper/pdf"
INFO_ROUTE = "/api/corpus/pdf"


def _get(client, route=BYTES_ROUTE, citekey=ANOMALY, **extra):
    return client.get(route, params={"citekey": citekey, **extra}, headers=AUTH)


@pytest.fixture
def papers(isolated_config, monkeypatch):
    seed(monkeypatch, keys=(OVERVIEW, ANOMALY))
    return config.BIB_FILE_PATH.parent / "files" / f"{ANOMALY}.pdf"


@pytest.mark.usefixtures("papers")
def test_the_bytes_are_served_as_a_pdf(client):
    answer = _get(client)
    assert answer.status_code == 200, answer.text
    assert answer.headers["content-type"] == "application/pdf"
    assert answer.content == (SAMPLE_FILES / f"{ANOMALY}.pdf").read_bytes()


def test_a_moved_pdf_is_404_with_the_reason(client, papers):
    papers.unlink()
    answer = _get(client)
    assert (answer.status_code, answer.json()["refusal"]["message"]) == (404, GONE)


@pytest.mark.usefixtures("papers")
def test_a_paper_without_a_pdf_is_404_and_its_info_says_why(client):
    assert _get(client, citekey=OVERVIEW).status_code == 404
    info = _get(client, INFO_ROUTE, OVERVIEW).json()
    assert (info["path"], info["reason"]) == (None, NO_PDF)


def test_a_link_that_leaves_the_folder_is_never_served(client, papers, tmp_path_factory):
    outside = tmp_path_factory.mktemp("elsewhere") / "outside.pdf"
    outside.write_bytes(b"secret")
    papers.unlink()
    papers.symlink_to(outside)
    answer = _get(client)
    assert answer.status_code == 404
    assert b"secret" not in answer.content


@pytest.mark.usefixtures("papers")
@pytest.mark.parametrize("route", [BYTES_ROUTE, INFO_ROUTE])
def test_an_extra_parameter_is_refused(client, route):
    assert _get(client, route, path="/etc/passwd").status_code == 422


@pytest.mark.usefixtures("papers")
@pytest.mark.parametrize("route", [BYTES_ROUTE, INFO_ROUTE])
def test_no_token_is_refused(client, route):
    assert client.get(route, params={"citekey": ANOMALY}).status_code == 401


def test_serving_a_pdf_changes_nothing(client, papers, tmp_path):
    freeze(tmp_path)
    before = tree_state(tmp_path)
    assert _get(client).status_code == 200
    assert _get(client, INFO_ROUTE).status_code == 200
    assert tree_state(tmp_path) == before


PLACE_ROUTE = "/api/draft/paper"


@pytest.fixture
def boxed(papers):
    plant_sidecar(OVERVIEW, [{"text": LONG, "page": 1, "bbox": [50, 700, 300, 600]}])


@pytest.mark.usefixtures("boxed")
def test_a_place_on_a_page_answers_its_passage(client):
    answer = _get(client, PLACE_ROUTE, OVERVIEW, page=1, at=["60,650", "70,640"]).json()
    assert (answer["selection"], answer["focus"]) == ("one", 0)
    assert (answer["passages"][0]["text"], answer["box"]) == (LONG, [50, 700, 300, 600])


@pytest.mark.usefixtures("boxed")
def test_the_words_are_read_when_no_box_holds_the_place(client):
    answer = _get(client, PLACE_ROUTE, OVERVIEW, page=1, at="1,1", words="no single sensor")
    assert answer.json()["selection"] == "one"


@pytest.mark.usefixtures("boxed")
def test_a_digest_answers_the_passage_with_its_box(client):
    answer = _get(client, PLACE_ROUTE, OVERVIEW, passage=passage_digest(LONG))
    assert answer.json()["box"] == [50, 700, 300, 600]


@pytest.mark.usefixtures("boxed")
def test_the_reader_s_own_payload_has_neither_new_key(client):
    assert not {"selection", "box"} & _get(client, "/api/paper", OVERVIEW).json().keys()
