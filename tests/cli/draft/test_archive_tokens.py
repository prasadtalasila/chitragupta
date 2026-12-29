import io
import json
import tarfile

import pytest

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import DossierError, _archive_tokens
from chitragupta.core.draft.dossier._archive import (
    build_dossier_export,
    build_dossier_restore,
    restore,
)
from tests.archive_kit import tar_with
from tests.kits.draft import versioned_draft


def _row(draft, session, kind="mark"):
    return {
        "v": 1,
        "ts": "2026-12-14T10:00:00Z",
        "kind": kind,
        "harness": "codex",
        "session": session,
        "draft": draft,
    }


def _log(*rows):
    path = config.CONTENT_DIR / "tokens.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    return path


def _lines():
    return [
        json.loads(line) for line in (config.CONTENT_DIR / "tokens.jsonl").read_text().splitlines()
    ]


def _bundle_rows(archive):
    with tarfile.open(archive, "r:gz") as tar:
        return [json.loads(line) for line in tar.extractfile("tokens.jsonl").read().splitlines()]


def _two_drafts():
    versioned_draft("survey.md")
    versioned_draft("other.md")


def test_export_of_one_draft_bundles_only_its_lines(isolated_config, tmp_path):
    _two_drafts()
    _log(_row("dt/survey.md", "a"), _row("dt/other.md", "b"), _row(None, "c", kind="final"))

    payload = build_dossier_export(["dt/survey"], out=str(tmp_path / "b.tar.gz"))

    assert _bundle_rows(tmp_path / "b.tar.gz") == [_row("dt/survey.md", "a")]
    assert payload["tokens_lines"] == 1


def test_topic_export_takes_every_draft(isolated_config, tmp_path):
    _two_drafts()
    _log(_row("dt/survey.md", "a"), _row("dt/other.md", "b"))

    dossier.export(["dt"], tmp_path / "b.tar.gz")

    assert [row["session"] for row in _bundle_rows(tmp_path / "b.tar.gz")] == ["a", "b"]


def test_export_without_lines_has_no_member(isolated_config, tmp_path):
    _two_drafts()

    payload = build_dossier_export([], out=str(tmp_path / "b.tar.gz"))

    with tarfile.open(tmp_path / "b.tar.gz", "r:gz") as tar:
        assert "tokens.jsonl" not in tar.getnames()
    assert payload["tokens_lines"] == 0


def _exported(tmp_path, *rows):
    _two_drafts()
    _log(*rows)
    archive = tmp_path / "b.tar.gz"
    dossier.export([], archive)
    return archive


def test_restore_dry_run_counts_and_writes_nothing(isolated_config, tmp_path, capsys):
    archive = _exported(
        tmp_path, _row("dt/survey.md", "a"), _row("dt/survey.md", "b"), _row("dt/other.md", "c")
    )
    log = _log(_row("dt/survey.md", "a"), _row(None, "z", kind="final"))
    before = log.read_bytes()

    assert dossier_cli.main(["restore", str(archive)]) == 0

    assert "tokens.jsonl: 2 lines to add, 1 already present" in capsys.readouterr().out
    assert log.read_bytes() == before


def test_restore_force_appends_once(isolated_config, tmp_path):
    archive = _exported(tmp_path, _row("dt/survey.md", "a"), _row("dt/other.md", "c"))
    log = _log(_row(None, "z", kind="final"))
    before = log.read_bytes()

    first = build_dossier_restore(str(archive), force=True)
    second = build_dossier_restore(str(archive), force=True)

    assert (first["tokens_add"], first["tokens_present"]) == (2, 0)
    assert (second["tokens_add"], second["tokens_present"]) == (0, 2)
    assert log.read_bytes().startswith(before)
    assert _lines() == [
        _row(None, "z", kind="final"),
        _row("dt/survey.md", "a"),
        _row("dt/other.md", "c"),
    ]


def test_restore_force_text_says_added(isolated_config, tmp_path, capsys):
    archive = _exported(tmp_path, _row("dt/survey.md", "a"))
    _log()

    assert dossier_cli.main(["restore", str(archive), "--force"]) == 0

    assert "tokens.jsonl: 1 lines added, 0 already present" in capsys.readouterr().out


def test_a_bundle_with_no_member_says_nothing_about_tokens(isolated_config, tmp_path, capsys):
    archive = _exported(tmp_path)

    assert dossier_cli.main(["restore", str(archive)]) == 0

    assert "tokens.jsonl" not in capsys.readouterr().out


def _with_member(tmp_path, data):
    archive = tmp_path / "bad.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        info = tarfile.TarInfo("tokens.jsonl")
        info.size = len(data)
        tar.addfile(info, io.BytesIO(data))
    return archive


@pytest.mark.parametrize("data", [b"not json\n", b"[1, 2]\n"])
def test_a_malformed_line_refuses_the_whole_restore(isolated_config, tmp_path, data):
    archive = _with_member(tmp_path, data)

    with pytest.raises(DossierError, match="line 1"):
        build_dossier_restore(str(archive), force=True)

    assert not (config.CONTENT_DIR / "tokens.jsonl").exists()


@pytest.mark.parametrize("field", ["model", "draft", "skill", "agent"])
def test_a_line_whose_text_field_is_not_text_refuses_the_whole_restore(
    isolated_config, tmp_path, field
):
    good = _row("dt/survey.md", "a")
    data = (json.dumps(good) + "\n" + json.dumps({**good, field: ["a"]}) + "\n").encode()
    archive = _with_member(tmp_path, data)

    with pytest.raises(DossierError, match="line 2"):
        build_dossier_restore(str(archive), force=True)

    assert not (config.CONTENT_DIR / "tokens.jsonl").exists()


@pytest.mark.parametrize("draft", [["dt/survey.md"], {"x": 1}, 5])
def test_export_passes_over_a_line_whose_draft_is_not_text(isolated_config, tmp_path, draft):
    _two_drafts()
    _log(_row(draft, "bad"), _row("dt/survey.md", "a"))

    payload = build_dossier_export(["dt/survey"], out=str(tmp_path / "b.tar.gz"))

    assert _bundle_rows(tmp_path / "b.tar.gz") == [_row("dt/survey.md", "a")]
    assert payload["tokens_lines"] == 1


def test_export_text_names_the_lines(isolated_config, tmp_path, capsys):
    _two_drafts()
    _log(_row("dt/survey.md", "a"))

    assert dossier_cli.main(["export", "--out", str(tmp_path / "b.tar.gz")]) == 0

    assert "tokens.jsonl: 1 line(s) for these drafts" in capsys.readouterr().out


def test_the_log_skips_a_torn_line(isolated_config):
    from chitragupta.core.tokens import _log as log_module

    path = _log(_row("dt/survey.md", "a"))
    with path.open("a") as handle:
        handle.write('{"torn"\n[1]\n')

    assert log_module.rows() == [_row("dt/survey.md", "a")]


def test_two_token_members_refuse_the_whole_restore(isolated_config, tmp_path):
    log = _log(_row("dt/survey.md", "keep"))
    before = log.read_bytes()
    archive = tmp_path / "twice.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        for data in (b"", b"overwritten\n"):
            info = tarfile.TarInfo("tokens.jsonl")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))

    with pytest.raises(DossierError, match="2 times"):
        build_dossier_restore(str(archive), force=True)

    assert log.read_bytes() == before


def test_start_lines_and_subagent_marks_travel_and_are_restored_as_they_were(
    isolated_config, tmp_path
):
    own = {"fresh": 5, "cache_read": 0, "cache_write": 0, "output": 1}
    start = {**_row("dt/survey.md", "a", kind="start"), "agent": None, "own": None}
    mark = {**_row("dt/survey.md", "a"), "agent": "g1", "own": own}
    archive = _exported(tmp_path, start, mark)
    _log()

    payload = build_dossier_restore(str(archive), force=True)

    assert payload["tokens_add"] == 2
    assert _lines() == [start, mark]


def _planned(tmp_path, held, sent):
    _log().write_text(held, encoding="utf-8")
    plan = restore(tar_with(tmp_path / "b.tar.gz", {"tokens.jsonl": sent.encode()})).tokens
    return len(plan.add), plan.present


@pytest.mark.parametrize(
    "held, sent, equal",
    [
        ('{"draft":"a","x":1,"y":2}', '{"y":2,"x":1,"draft":"a"}', True),
        ('{"x":1}', '{"x":1.0}', True),
        ('{"x":1}', '{"x":true}', True),
        ('{"x":0.0}', '{"x":false}', True),
        ('{"x":-0.0}', '{"x":0}', True),
        ('{"x":{"y":[1,2]}}', '{"x":{"y":[1.0,2]}}', True),
        ('{"x":NaN}', '{"x":NaN}', True),
        ('{"x":Infinity}', '{"x":1e999}', True),
        ('{"x":1e30}', f'{{"x":{int(1e30)}}}', True),
        ('{"x":"\\u00e9"}', '{"x":"é"}', True),
        ('{"x":1e22}', '{"x":10000000000000000000000}', True),
        ('{"x":9007199254740993}', '{"x":9007199254740992.0}', False),
        (f'{{"x":1{"0" * 400}}}', f'{{"x":1{"0" * 400}}}', True),
        (f'{{"x":1{"0" * 400}}}', '{"x":1e999}', False),
        ('{"x":1e23}', '{"x":100000000000000000000000}', False),
        ('{"x":1}', '{"x":"1"}', False),
        ('{"x":1.5}', '{"x":1}', False),
        ('{"x":[1,2]}', '{"x":[2,1]}', False),
        ('{"x":[]}', '{"x":{}}', False),
        ('{"x":null}', "{}", False),
    ],
)
def test_a_line_is_already_present_when_python_calls_the_two_rows_equal(
    isolated_config, tmp_path, held, sent, equal
):
    assert (json.loads(held) == json.loads(sent)) is equal
    found = _planned(tmp_path, f"{held}\n", f"{sent}\n{sent}\n")
    assert found == ((0, 2) if equal else (1, 1))


def test_no_line_is_compared_with_every_other(isolated_config, tmp_path, monkeypatch):
    compared, loads = [], json.loads

    class Counted(dict):
        def __eq__(self, other):
            compared.append(other)
            return dict.__eq__(self, other)

    monkeypatch.setattr(json, "loads", lambda line: Counted(loads(line)))
    lines = [f'{{"n":{number}}}\n' for number in range(300)]
    assert _planned(tmp_path, "".join(lines[:100]), "".join(lines)) == (200, 100)
    assert compared == []


def test_a_line_too_deep_to_compare_is_refused_and_one_in_the_log_is_passed_over(
    isolated_config, tmp_path
):
    deep = '{"x":' + "[" * 1500 + "]" * 1500 + "}\n"
    assert _planned(tmp_path, deep + '{"x":1}\n', '{"x":1}\n') == (0, 1)
    with pytest.raises(DossierError, match="line 2 in the archive is not a token record"):
        _planned(tmp_path, deep, '{"x":1}\n' + deep)


def test_a_number_is_never_written_out(monkeypatch):
    written, dumps = [], json.dumps

    def spied(*args, **kwargs):
        text = dumps(*args, **kwargs)
        written.append(len(text))
        return text

    monkeypatch.setattr(json, "dumps", spied)
    line = b'{"x":[' + b",".join([b"1e308"] * 1000) + b"]}"
    ((_, same),) = _archive_tokens._parsed(line)
    assert len(same) == 32
    assert max(written) < 2 * len(line)


def test_a_row_is_checked_before_it_is_worked_on(monkeypatch):
    monkeypatch.setattr(_archive_tokens, "_same", lambda row: pytest.fail("worked on"))
    for line in (b"[1]", b'{"draft":5}'):
        with pytest.raises(DossierError, match="not a token record"):
            list(_archive_tokens._parsed(line))
