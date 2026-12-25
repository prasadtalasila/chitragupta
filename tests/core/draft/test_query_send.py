from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._outline import parse
from chitragupta.core.draft.dossier._picks import CHANGED, add_pick, chosen
from chitragupta.core.draft.paper_passages import paper_passages, passage_digest
from chitragupta.core.draft.query import build_query_run, build_query_send
from chitragupta.core.policy import scope
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused, WriteScopeRefused
from tests.core.draft.query_kit import FACTORY, OVERVIEW, para, paper

HEADING = "2. Keeping the twin true"
QUERY = "harbour tidal crane"


def overview(records):
    paper(OVERVIEW, records, docling=records, title="Overview")


@pytest.fixture
def saved(drafted):
    overview([para("a harbour tidal crane", page=4), para("harbour tidal")])
    paper(FACTORY, text="harbour", title="Factory")
    found = build_query_run(QUERY, save=True)
    kinds = {p["number"]: p["kind"] for each in found["papers"] for p in each["passages"]}
    assert kinds == {1: "passage", 2: "passage", 3: "window"}
    return found["saved"]


def outline(draft):
    return dossier_dir(draft) / "outline.md"


def send(saved, draft, passages=None, heading=HEADING, apply=True, **extra):
    return build_query_send(
        saved, draft=str(draft), heading=heading, passages=passages, apply=apply, **extra
    )


def test_the_query_and_the_chosen_passages_go_under_the_section(saved, drafted):
    found = send(saved, drafted, [1, 2])
    section = parse(outline(drafted).read_text("utf-8")).sections[HEADING]
    assert section.queries == [QUERY]
    assert [(pick.citekey, pick.page) for pick in section.picks] == [(OVERVIEW, 4), (OVERVIEW, 1)]
    assert found["queries"] == [f"- {QUERY}"]
    assert [line[:40] for line in found["picks"]] == [
        f"- `{OVERVIEW}`, p. 4: a harbour"[:40],
        f"- `{OVERVIEW}`, p. 1: harbour tidal"[:40],
    ]
    assert (found["heading"], found["skeleton"], found["applied"]) == (HEADING, True, True)
    assert found["draft"].endswith(drafted.name)
    assert found["outline"].endswith("outline.md")


def test_showing_the_lines_writes_nothing(saved, drafted):
    shown = send(saved, drafted, [1], apply=False)
    assert not outline(drafted).exists()
    applied = send(saved, drafted, [1])
    assert (shown["queries"], shown["picks"]) == (applied["queries"], applied["picks"])
    assert (shown["applied"], shown["skeleton"]) == (False, True)


def test_no_passages_sends_the_query_alone(saved, drafted):
    found = send(saved, drafted)
    assert (found["queries"], found["picks"]) == ([f"- {QUERY}"], [])


def test_sending_twice_adds_nothing_and_writes_no_file(saved, drafted, monkeypatch):
    send(saved, drafted, [1])
    monkeypatch.setattr("chitragupta.core.draft.query._send.write_draft_file", None)
    again = send(saved, drafted, [1])
    assert (again["queries"], again["picks"], again["skeleton"]) == ([], [], False)


def test_one_changed_passage_writes_nothing(saved, drafted):
    overview([para("a harbour tidal crane", page=4), para("rewritten")])
    with pytest.raises(Conflict, match=CHANGED):
        send(saved, drafted, [1, 2])
    assert not outline(drafted).exists()


@pytest.mark.parametrize("number", [0, 4, 3])
def test_a_number_that_names_no_pickable_passage_is_refused(saved, drafted, number):
    with pytest.raises(UsageRefused, match=f"{number}"):
        send(saved, drafted, [1, number])


def test_a_heading_that_is_not_there_is_refused(saved, drafted):
    with pytest.raises(NotFound):
        send(saved, drafted, heading="Nowhere")
    assert not outline(drafted).exists()


def test_a_draft_with_no_dossier_is_refused(saved, drafted):
    with pytest.raises(NotFound, match="No dossier"):
        send(saved, drafted.with_name("other.md"))


def test_with_neither_outline_nor_draft_it_is_refused(saved, drafted):
    drafted.unlink()
    with pytest.raises(Conflict, match="no outline and no draft"):
        send(saved, drafted)


def test_an_agent_cannot_start_an_outline(saved, drafted):
    grant = scope.Scope(None)
    with pytest.raises(WriteScopeRefused):
        send(saved, drafted, write_scope=grant)
    from chitragupta.core.draft.query._send import send as write

    with scope.override(grant), pytest.raises(WriteScopeRefused, match="only a person starts one"):
        write(Path(drafted), HEADING, QUERY, [], apply=True)
    assert not outline(drafted).exists()


def test_a_crlf_outline_on_disk_keeps_its_line_ends(saved, drafted):
    outline(drafted).write_bytes(f"## {HEADING}\r\nbrief: b\r\n".encode())
    send(saved, drafted, [1])
    digest = passage_digest(paper_passages(OVERVIEW)["passages"][1]["text"])
    add_pick(drafted, HEADING, chosen(OVERVIEW, 1, digest))
    held = outline(drafted).read_bytes()
    assert held.count(b"\r\n") == held.count(b"\n") == 9


def test_the_saved_query_does_not_change(saved, drafted):
    path = config.QUERIES_DIR / f"{saved}.json"
    before = path.read_bytes()
    send(saved, drafted, [1])
    assert path.read_bytes() == before


def test_nothing_to_add_is_not_said_to_be_applied(drafted):
    from chitragupta.core.draft.query._send import send as write

    assert write(Path(drafted), HEADING, " ", [], apply=True)["applied"] is False
    assert not outline(drafted).exists()
