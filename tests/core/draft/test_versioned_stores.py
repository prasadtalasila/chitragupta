import json

import pytest

from chitragupta.core import _file_lock, config
from chitragupta.core.draft import actions
from chitragupta.core.draft.query import _store as queries
from chitragupta.core.draft.style import _preference_store as preferences
from chitragupta.core.refusals import Conflict, NotFound

QUERY = "20260101-heat-abcdef"
ACTION = {"name": "Lead", "instruction": "Put the finding first."}
HELD = {
    "actions": {"actions": [ACTION]},
    "preferences": {"preferences": [], "declined": [{"id": "x", "date": "d", "count": 1}]},
    "query": {
        "query": "heat",
        "mode": "keyword",
        "collection": None,
        "k": 1,
        "reranked": False,
        "saved_at": "2026-01-01T00:00:00+00:00",
        "corpus": "c",
        "papers": [],
        "summary": None,
    },
}
READ = {
    "actions": actions.build_actions_list,
    "preferences": preferences.read,
    "query": lambda: queries.load(QUERY),
}
DAMAGED = {
    "actions": (
        Conflict,
        "{} is damaged and cannot be read. Fix or delete it; nothing was changed.",
    ),
    "preferences": (
        preferences.Unreadable,
        "{} is damaged and cannot be read. Delete it or restore it from a backup; "
        "nothing was changed.",
    ),
    "query": (
        queries.QueryUnreadable,
        f"The saved query `{QUERY}` is damaged and cannot be read. Delete it to clear it away.",
    ),
}
NEWER = "{} was written by a later version of chitragupta. Update chitragupta to read it."
LATER = {
    "actions": (Conflict, NEWER),
    "preferences": (preferences.Unreadable, NEWER),
    "query": (queries.QueryFromLater, NEWER.format(f"The saved query `{QUERY}`")),
}
BUSY = "Another change to the {} is under way. Try again in a moment."


@pytest.fixture(name="store", params=HELD)
def fixture_store(request, isolated_config):
    path = {
        "actions": config.ACTIONS_PATH,
        "preferences": config.PREFERENCES_PATH,
        "query": config.QUERIES_DIR / f"{QUERY}.json",
    }[request.param]
    path.parent.mkdir(parents=True, exist_ok=True)
    return request.param, path


def refusal(name):
    try:
        READ[name]()
    except Conflict as exc:
        return type(exc), str(exc)
    return None


def said(words, name, path):
    kind, text = words[name]
    return kind, text.format(path)


@pytest.mark.parametrize(
    "data", [b"{", b"\xff", b"[]", b"null", b"3", b"{}", b'{"v": 1}', b"\xef\xbb\xbf{}"]
)
def test_a_file_that_is_not_the_stores_own_is_damaged(store, data):
    name, path = store
    path.write_bytes(data)
    assert refusal(name) == said(DAMAGED, name, path)
    assert path.read_bytes() == data


@pytest.mark.parametrize("opening", ["[", '{"v":'])
def test_a_file_nested_too_deeply_to_read_is_damaged(store, opening):
    name, path = store
    path.write_text(opening * 200_000, encoding="utf-8")
    assert refusal(name) == said(DAMAGED, name, path)


def test_a_folder_in_its_place_is_damaged(store):
    name, path = store
    path.mkdir()
    assert refusal(name) == said(DAMAGED, name, path)


@pytest.mark.parametrize("version", [0, -1, "1", None, 2.0])
def test_a_version_it_never_wrote_is_damaged(store, version):
    name, path = store
    path.write_text(json.dumps({"v": version, **HELD[name]}), encoding="utf-8")
    assert refusal(name) == said(DAMAGED, name, path)


@pytest.mark.parametrize("version", [True, 1.0])
def test_only_a_saved_query_takes_a_version_that_equals_its_own(store, version):
    name, path = store
    path.write_text(json.dumps({"v": version, **HELD[name]}), encoding="utf-8")
    assert refusal(name) == (None if name == "query" else said(DAMAGED, name, path))


@pytest.mark.parametrize("rest", [True, False])
def test_a_later_version_is_named_whatever_else_the_file_holds(store, rest):
    name, path = store
    held = HELD[name] if rest else {}
    path.write_text(json.dumps({"v": 2, **held}), encoding="utf-8")
    assert refusal(name) == said(LATER, name, path)


def test_no_file_is_nothing_saved_or_no_such_query(isolated_config):
    assert [row["built_in"] for row in actions.build_actions_list()["actions"]] == [True] * 3
    assert preferences.read() == ([], [])
    with pytest.raises(NotFound):
        queries.load(QUERY)


def test_a_lock_someone_holds_is_named_and_nothing_is_written(isolated_config):
    changes = {
        "actions": (config.ACTIONS_PATH, lambda: actions.build_actions_delete("Lead")),
        "preferences": (config.PREFERENCES_PATH, lambda: preferences.change(lambda *kept: kept)),
    }
    for name, (path, change) in changes.items():
        with _file_lock.held(path.with_name(f".{name}.lock")):
            with pytest.raises(Conflict) as busy:
                change()
        assert (type(busy.value), str(busy.value)) == (Conflict, BUSY.format(name))
        assert not path.exists()


def test_each_store_writes_its_version_first_and_letters_as_they_are(ledger_con):
    actions.build_actions_save("Å", instruction="Say it — plainly.")
    declined = [{"id": "å", "date": "d", "count": 1}]
    preferences.change(lambda *_: ([], declined))
    saved = queries.save("Łódź", "keyword", 1, [])
    query = json.dumps(saved, indent=2, ensure_ascii=False)
    written = {
        config.ACTIONS_PATH: {
            "v": 1,
            "actions": [{"name": "Å", "instruction": "Say it — plainly."}],
        },
        config.PREFERENCES_PATH: {"v": 1, "preferences": [], "declined": declined},
    }
    for path, held in written.items():
        text = json.dumps(held, indent=2, ensure_ascii=False)
        assert path.read_text(encoding="utf-8") == text + "\n"
    path = config.QUERIES_DIR / f"{saved['id']}.json"
    assert path.read_text(encoding="utf-8") == query + "\n"
    assert query.startswith('{\n  "v": 1,\n')
