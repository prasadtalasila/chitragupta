import json
import sqlite3
from pathlib import Path

import pytest

from chitragupta.core.tokens import _claude, _codex, _opencode


def _write(path: Path, lines: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join((x if isinstance(x, str) else json.dumps(x)) + "\n" for x in lines),
        encoding="utf-8",
    )


def _assistant(msg, out, fresh=1, read=0, write=0, model="claude-sonnet-5-5"):
    return {
        "type": "assistant",
        "requestId": f"req_{msg}",
        "message": {
            "id": msg,
            "model": model,
            "usage": {
                "input_tokens": fresh,
                "cache_read_input_tokens": read,
                "cache_creation_input_tokens": write,
                "output_tokens": out,
            },
        },
    }


def test_claude_keeps_last_entry_per_message(tmp_path):
    path = tmp_path / "s1.jsonl"
    _write(
        path,
        [
            {"type": "user", "message": {"content": "x"}},
            _assistant("msg_1", 10),
            _assistant("msg_1", 50),
            _assistant("msg_2", 5, model="claude-opus-5"),
        ],
    )
    got = _claude.reading(path)
    assert got.usage["output"] == 55
    assert got.usage["fresh"] == 2
    assert got.usage["reasoning"] is None
    assert got.usage["cost_usd"] is None
    assert got.model == "claude-opus-5"


def test_claude_adds_subagent_files(tmp_path):
    main = tmp_path / "s1.jsonl"
    _write(main, [_assistant("msg_1", 1, 146, 7081675, 185303)])
    _write(
        tmp_path / "s1" / "subagents" / "agent-a.jsonl",
        [_assistant("msg_9", 1, 88, 342070, 173871)],
    )
    usage = _claude.reading(main).usage
    assert usage["fresh"] == 146 + 88
    assert usage["cache_read"] == 7081675 + 342070
    assert usage["cache_write"] == 185303 + 173871


def test_claude_adds_nested_subagent_files(tmp_path):
    main = tmp_path / "s1.jsonl"
    _write(main, [_assistant("msg_1", 5)])
    _write(tmp_path / "s1" / "subagents" / "a" / "agent-b.jsonl", [_assistant("msg_2", 11)])
    assert _claude.reading(main).usage["output"] == 16


def test_claude_skips_truncated_last_line(tmp_path):
    path = tmp_path / "s1.jsonl"
    _write(path, [_assistant("msg_1", 7), '{"type":"assist'])
    assert _claude.reading(path).usage["output"] == 7


def test_claude_ignores_synthetic_model(tmp_path):
    path = tmp_path / "s1.jsonl"
    _write(
        path,
        [_assistant("msg_1", 4), _assistant("msg_2", 0, 0, model="<synthetic>")],
    )
    got = _claude.reading(path)
    assert got.model == "claude-sonnet-5-5"
    assert got.usage["output"] == 4


def test_claude_falls_back_to_request_id(tmp_path):
    path = tmp_path / "s1.jsonl"
    line = _assistant("msg_1", 3)
    del line["message"]["id"]
    _write(path, [line, line])
    assert _claude.reading(path).usage["output"] == 3


def test_claude_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        _claude.reading(tmp_path / "none.jsonl")


def _token_count(inp, cached, out, reasoning=0):
    return {
        "type": "event_msg",
        "payload": {
            "type": "token_count",
            "info": {
                "total_token_usage": {
                    "input_tokens": inp,
                    "cached_input_tokens": cached,
                    "cache_write_input_tokens": 0,
                    "output_tokens": out,
                    "reasoning_output_tokens": reasoning,
                    "total_tokens": inp + out,
                }
            },
        },
    }


def test_codex_takes_last_token_count_and_splits_cached(tmp_path):
    path = tmp_path / "rollout-a-b.jsonl"
    _write(
        path,
        [
            {"type": "turn_context", "payload": {"model": "gpt-5"}},
            _token_count(100, 50, 5),
            {"type": "event_msg", "payload": {"type": "token_count", "info": None}},
            _token_count(13138, 6428, 476, 9),
            '{"type":"event_',
        ],
    )
    got = _codex.reading(path)
    assert got.usage == {
        "fresh": 6710,
        "cache_read": 6428,
        "cache_write": 0,
        "output": 476,
        "reasoning": 9,
        "cost_usd": None,
    }
    assert got.model == "gpt-5"


def test_codex_without_token_count_is_zero(tmp_path):
    path = tmp_path / "rollout-a-b.jsonl"
    _write(path, [{"type": "session_meta", "payload": {}}])
    got = _codex.reading(path)
    assert got.usage["fresh"] == 0
    assert got.model is None


def test_codex_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        _codex.reading(tmp_path / "none.jsonl")


def _db(path: Path) -> None:
    con = sqlite3.connect(path)
    con.execute(
        "CREATE TABLE session (id TEXT, parent_id TEXT, cost REAL, "
        "tokens_input INTEGER, tokens_output INTEGER, tokens_reasoning INTEGER, "
        "tokens_cache_read INTEGER, tokens_cache_write INTEGER, model TEXT)"
    )
    model = json.dumps({"id": "qwen3.6-35b-a3b", "providerID": "local"})
    con.executemany(
        "INSERT INTO session VALUES (?,?,?,?,?,?,?,?,?)",
        [
            ("root", None, 0.5, 11901, 211, 4, 11826, 0, model),
            ("kid", "root", 0.25, 100, 10, 1, 0, 2, None),
            ("grandkid", "kid", 0.0, 0, 0, 0, 0, 0, None),
            ("other", None, 9.0, 999, 999, 999, 999, 999, None),
        ],
    )
    con.commit()
    con.close()


def test_opencode_sums_session_and_children(tmp_path):
    db = tmp_path / "opencode.db"
    _db(db)
    got = _opencode.reading(db, "root")
    assert got.usage == {
        "fresh": 12001,
        "cache_read": 11826,
        "cache_write": 2,
        "output": 221,
        "reasoning": 5,
        "cost_usd": 0.75,
    }
    assert got.model == "qwen3.6-35b-a3b"


def test_opencode_opens_read_only(tmp_path, monkeypatch):
    db = tmp_path / "opencode.db"
    _db(db)
    real = sqlite3.connect
    seen = []

    def spy(target, *args, **kwargs):
        seen.append(target)
        return real(target, *args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", spy)
    _opencode.reading(db, "root")
    assert len(seen) == 1
    assert seen[0].endswith("?mode=ro")


def test_opencode_path_with_uri_characters(tmp_path):
    folder = tmp_path / "a#b%20c d"
    folder.mkdir()
    db = folder / "opencode.db"
    _db(db)
    assert _opencode.reading(db, "root").usage["output"] == 221


def test_opencode_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        _opencode.reading(tmp_path / "none.db", "root")


def test_claude_skips_non_object_lines_and_entries_without_a_model(tmp_path):
    path = tmp_path / "s1.jsonl"
    no_usage = {"type": "assistant", "message": {"id": "msg_3", "model": "other"}}
    _write(
        path,
        [_assistant("msg_1", 4), "[1, 2]", _assistant("msg_2", 3, model=None), no_usage],
    )
    got = _claude.reading(path)
    assert got.model == "claude-sonnet-5-5"
    assert got.usage["output"] == 7


def test_codex_skips_rows_without_a_payload_object_or_a_total(tmp_path):
    path = tmp_path / "rollout-a-b.jsonl"
    _write(
        path,
        [
            _token_count(100, 50, 5),
            {"type": "event_msg", "payload": "text"},
            {"type": "event_msg", "payload": {"type": "token_count", "info": {"x": 1}}},
        ],
    )
    assert _codex.reading(path).usage["output"] == 5


@pytest.mark.parametrize("model", ["qwen", "[1]"])
def test_opencode_model_that_is_not_a_json_object_is_none(tmp_path, model):
    db = tmp_path / "opencode.db"
    _db(db)
    con = sqlite3.connect(db)
    con.execute("UPDATE session SET model = ? WHERE id = 'root'", (model,))
    con.commit()
    con.close()
    got = _opencode.reading(db, "root")
    assert (got.model, got.effort) == (None, None)


def test_claude_reports_the_last_main_reply_effort(tmp_path):
    main = tmp_path / "s1.jsonl"
    _write(
        main,
        [
            {**_assistant("msg_1", 1), "effort": "low"},
            {**_assistant("msg_2", 1), "effort": "high"},
            _assistant("msg_3", 0, model="<synthetic>"),
        ],
    )
    _write(
        tmp_path / "s1" / "subagents" / "agent-a.jsonl",
        [{**_assistant("msg_9", 1), "effort": "max"}],
    )
    assert _claude.reading(main).effort == "high"


def test_claude_reports_no_effort_when_the_last_reply_has_none(tmp_path):
    path = tmp_path / "s1.jsonl"
    _write(path, [{**_assistant("msg_1", 1), "effort": "low"}, _assistant("msg_2", 1)])
    assert _claude.reading(path).effort is None


def test_codex_reports_the_last_turns_effort(tmp_path):
    path = tmp_path / "rollout-a-b.jsonl"
    turns = [{"model": "gpt-5", "effort": "low"}, {"model": "gpt-5", "effort": "high"}]
    _write(path, [{"type": "turn_context", "payload": turn} for turn in turns])
    assert _codex.reading(path).effort == "high"


def test_codex_reports_no_effort_when_the_last_turn_has_none(tmp_path):
    path = tmp_path / "rollout-a-b.jsonl"
    turns = [{"model": "gpt-5", "effort": "low"}, {"model": "local", "effort": None}]
    _write(path, [{"type": "turn_context", "payload": turn} for turn in turns])
    assert _codex.reading(path).effort is None


@pytest.mark.parametrize(
    ("model", "effort"),
    [
        ({"id": "m", "variant": "high"}, "high"),
        ({"id": "m", "variant": "none"}, "none"),
        ({"id": "m", "variant": "default"}, None),
        ({"id": "m"}, None),
        ({"id": "m", "variant": 3}, None),
    ],
)
def test_opencode_reports_the_variant_as_the_effort(tmp_path, model, effort):
    db = tmp_path / "opencode.db"
    _db(db)
    con = sqlite3.connect(db)
    con.execute("UPDATE session SET model = ? WHERE id = 'root'", (json.dumps(model),))
    con.commit()
    con.close()
    assert _opencode.reading(db, "root").effort == effort
