import pytest

from chitragupta.webapp.agent.scope_files import ScopeDirectory
from chitragupta.webapp.agent.sessions import Sessions
from tests.webapp.agent.test_session import _layout

DRAFT = "content/drafts/rag/a.md"


class _Binder:
    def __init__(self, draft):
        self._draft = draft

    def state(self):
        return self._draft and {"draft": self._draft}


class _Session:
    def __init__(self, draft):
        self.binder = _Binder(draft)


@pytest.fixture
def sessions(tmp_path):
    scopes = ScopeDirectory(tmp_path)
    layout = _layout(tmp_path, scopes)
    (layout.drafts / "rag").mkdir(parents=True)
    (layout.drafts / "rag" / "a.md").write_text("# A\n", encoding="utf-8")
    found = Sessions(lambda _file: None, scopes, layout)
    found._all = [_Session(DRAFT), _Session(None), _Session("content/drafts/rag/b.md")]
    return found, layout


@pytest.mark.parametrize("spelled", ["{}", "./{}", "content/drafts/rag/../rag/a.md", "{root}/{}"])
def test_a_session_is_found_by_its_draft_under_any_spelling(sessions, spelled):
    found, layout = sessions
    held = found.bound_to(spelled.format(DRAFT, root=layout.root))
    assert held == found._all[:1]


def test_a_session_is_found_by_its_draft_in_another_case_where_the_file_system_folds_case(
    sessions,
):
    found, layout = sessions
    if not (layout.drafts / "RAG").exists():
        pytest.skip("this file system keeps case apart")
    assert found.bound_to("content/drafts/RAG/a.md") == found._all[:1]


def test_no_session_is_found_for_a_draft_none_is_bound_to(sessions):
    found, _ = sessions
    assert found.bound_to("content/drafts/rag/c.md") == []
