import os
import sqlite3
import subprocess
import time
from pathlib import Path

import pytest

from chitragupta.core import config
from tests.cli._purity import Unsealed, assert_renders_from_its_payload, render_sealed


def _lines(payload):
    return "".join(f"{row['key']}: {row['n']:.2f}\n" for row in payload["rows"])


def test_a_renderer_of_its_payload_alone_passes(tmp_path, monkeypatch):
    payload = {"rows": [{"key": "a", "n": 1.5}, {"key": "b", "n": 2}], "note": None}
    assert_renders_from_its_payload(_lines, payload, tmp_path, monkeypatch)


@pytest.mark.parametrize(
    "reach",
    [
        lambda: open("ledger.txt", encoding="utf-8"),
        lambda: Path("draft.md").read_text(encoding="utf-8"),
        lambda: Path("draft.md").read_bytes(),
        lambda: Path("draft.md").open(encoding="utf-8"),
        lambda: sqlite3.connect("ledger.sqlite"),
        lambda: subprocess.run(["true"], check=False),
        lambda: time.time(),
    ],
    ids=["open", "read_text", "read_bytes", "path-open", "sqlite", "subprocess", "clock"],
)
def test_a_renderer_that_reaches_past_its_payload_fails(tmp_path, monkeypatch, reach):
    def render(payload):
        try:
            reach()
        except Exception:  # noqa: BLE001 -- a renderer that swallows the refusal must still fail
            pass
        return _lines(payload)

    with pytest.raises(Unsealed):
        assert_renders_from_its_payload(render, {"rows": []}, tmp_path, monkeypatch)


def test_a_renderer_that_reads_a_type_json_does_not_keep_fails(tmp_path, monkeypatch):
    def render(payload):
        return "pair\n" if isinstance(payload["span"], tuple) else "list\n"

    with pytest.raises(AssertionError):
        assert_renders_from_its_payload(render, {"span": (1, 2)}, tmp_path, monkeypatch)


def test_a_payload_holding_a_path_fails(tmp_path, monkeypatch):
    with pytest.raises(TypeError):
        assert_renders_from_its_payload(_lines, {"rows": [], "p": Path("x")}, tmp_path, monkeypatch)


def test_the_renderer_runs_in_an_empty_folder_with_every_config_path_pointed_at_it(
    tmp_path, monkeypatch
):
    empty = tmp_path / "empty"
    empty.mkdir()
    seen = render_sealed(
        lambda _payload: (os.getcwd(), config.LEDGER_PATH, config.DRAFTS_DIR),
        {},
        empty,
        monkeypatch,
    )
    assert seen == (str(empty), empty, empty)
    assert config.LEDGER_PATH != empty
    assert os.getcwd() != str(empty)
