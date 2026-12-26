import pytest

from chitragupta.core import config
from chitragupta.core.draft.actions import build_actions_save
from chitragupta.core.fingerprint import fingerprint
from chitragupta.core.refusals import NotFound
from chitragupta.webapp._routes import draft_text
from chitragupta.webapp.agent._rewrite import GONE, MAX_THREADS
from chitragupta.webapp.agent._session_kit import HandingOver, RewriteRuns
from chitragupta.webapp.agent.routes import HANDING_OVER, REWRITING
from tests.document_schemas import mismatch
from tests.webapp.agent.rewrite_kit import TIGHTEN, WORDS, span_of
from tests.webapp.authored import HEADERS, SURVEY, TUTORIAL

REWRITE = "/api/agent/rewrite"
REFINE = f"{REWRITE}/refine"
STATE = f"{REWRITE}/state"
FORGET = f"{REWRITE}/forget"
THREAD = "ab" * 8

pytestmark = pytest.mark.usefixtures("project")


def post(client, path, body):
    return client.post(path, json=body, headers=HEADERS)


class _Agent:
    def __init__(self):
        self.asked, self.refined, self.forgotten, self.raises = [], [], [], None

    async def rewrite(self, new, choice):
        if self.raises:
            raise self.raises
        self.asked.append((new, choice))
        return THREAD

    async def refine(self, thread, words, choice):
        if thread != THREAD:
            raise NotFound(GONE)
        self.refined.append((thread, words, choice))
        return thread

    def threads(self, ids):
        return []

    def forget(self, ids):
        self.forgotten.extend(ids)


@pytest.fixture
def agent(client, monkeypatch):
    made = _Agent()
    with monkeypatch.context() as patched:
        patched.setitem(client.app.app.state.sessions._tabs, "t1", made)
        yield made


def asking(**changed):
    path = config.PROJECT_ROOT.joinpath(SURVEY).relative_to(config.PROJECT_ROOT)
    given = {"draft": SURVEY, "expect": fingerprint([path]), "span": span_of(WORDS)}
    given |= {"tab": "t1", "action": "tighten", **changed}
    return {name: value for name, value in given.items() if value is not None}


def test_a_built_in_action_is_asked_for_by_its_id(client, agent):
    answer = post(client, REWRITE, asking(model="m", effort="low"))
    assert (answer.status_code, answer.json()) == (202, {"id": THREAD})
    assert mismatch(answer.json(), "api/agent-rewrite") is None
    ((new, choice),) = agent.asked
    assert (new.draft, new.action, new.label, new.short) == (
        SURVEY,
        "tighten",
        "Tighten",
        "Tighten",
    )
    assert (new.instruction, new.ground, new.selected.words) == (TIGHTEN, False, WORDS)
    assert choice == {"model": "m", "effort": "low"}


@pytest.mark.parametrize(
    "action, group, label, ground",
    [("ground", "ground", "Add citation", True), ("Lead with it", "own", "Lead with it", False)],
)
def test_an_edited_or_saved_action_is_grouped_for_the_journal(
    client, agent, action, group, label, ground
):
    build_actions_save(action, instruction="Do it my way.")
    assert post(client, REWRITE, asking(action=action)).status_code == 202
    new = agent.asked[0][0]
    assert (new.action, new.label, new.short, new.ground) == (group, label, label, ground)
    assert new.instruction == "Do it my way."


def test_an_own_instruction_is_its_own_label(client, agent):
    body = asking(action=None, instruction=" lead  with\nthe result ")
    assert post(client, REWRITE, body).status_code == 202
    new = agent.asked[0][0]
    assert (new.action, new.short, new.ground) == ("own", "Rewrite", False)
    assert new.label == 'Own instruction, "lead with the result"'
    assert new.instruction == "lead with the result"


def test_a_draft_that_moved_is_refused(client, agent):
    answer = post(client, REWRITE, asking(expect="0" * 64))
    assert answer.status_code == 409
    assert answer.json()["refusal"]["message"] == draft_text.MOVED
    assert agent.asked == []


@pytest.mark.parametrize(
    "changed, status",
    [
        ({"tab": "t2"}, 404),
        ({"tab": "-" * 65}, 422),
        ({"draft": "content/drafts/../../config.md"}, 422),
        ({"draft": "content/drafts/dt-overview/none.md"}, 404),
        ({"expect": "x"}, 422),
        ({"action": None}, 422),
        ({"instruction": "Both."}, 422),
        ({"action": None, "instruction": " "}, 422),
        ({"action": None, "instruction": "x" * 501}, 422),
        ({"action": "no such action"}, 404),
        ({"span": {"from_line": 0, "from_col": 0, "to_line": 1, "to_col": 1}}, 422),
        ({"span": {"from_line": 1, "from_col": 0, "to_line": 1, "to_col": 9}}, 400),
        ({"text": "mine"}, 422),
    ],
)
def test_what_cannot_be_asked_for_is_refused(client, agent, changed, status):
    assert post(client, REWRITE, asking(**changed)).status_code == status
    assert agent.asked == []


def test_a_link_in_the_drafts_folder_is_refused(client, agent):
    path = config.PROJECT_ROOT / SURVEY
    body = asking()
    path.unlink()
    path.symlink_to(config.PROJECT_ROOT / TUTORIAL)
    assert post(client, REWRITE, body).status_code == 403
    assert agent.asked == []


@pytest.mark.parametrize("raised, detail", [(RewriteRuns, REWRITING), (HandingOver, HANDING_OVER)])
def test_a_refusal_says_what_to_do(client, agent, raised, detail):
    agent.raises = raised()
    answer = post(client, REWRITE, asking())
    assert (answer.status_code, answer.json()) == (409, {"detail": detail})


@pytest.mark.parametrize("words, sent", [(None, None), (" shorter ", "shorter")])
def test_a_follow_up_names_its_thread(client, agent, words, sent):
    answer = post(client, REFINE, {"tab": "t1", "id": THREAD, "words": words})
    assert (answer.status_code, answer.json()) == (202, {"id": THREAD})
    assert agent.refined == [(THREAD, sent, {"model": None, "effort": None})]


@pytest.mark.parametrize(
    "body, status",
    [
        ({"id": THREAD}, 422),
        ({"id": "x", "words": None}, 422),
        ({"id": THREAD, "words": "x" * 501}, 422),
        ({"id": "0" * 16, "words": None}, 404),
    ],
)
def test_a_follow_up_that_cannot_be_asked_for_is_refused(client, agent, body, status):
    assert post(client, REFINE, {"tab": "t1", **body}).status_code == status
    assert agent.refined == []


def test_the_page_asks_for_its_threads_and_forgets_them(client, agent):
    body = {"tab": "t1", "ids": [THREAD]}
    found = post(client, STATE, body)
    assert (found.status_code, found.json()) == (200, {"threads": []})
    assert mismatch(found.json(), "api/agent-rewrite-state") is None
    assert post(client, FORGET, body).status_code == 202
    assert agent.forgotten == [THREAD]


@pytest.mark.parametrize("path", [STATE, FORGET])
@pytest.mark.parametrize("ids", [["x"], [THREAD] * (MAX_THREADS + 1)])
def test_ids_it_never_gave_are_refused(client, agent, path, ids):
    assert post(client, path, {"tab": "t1", "ids": ids}).status_code == 422
