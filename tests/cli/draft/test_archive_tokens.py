import io
import json
import tarfile

import pytest

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier._archive import build_dossier_export, build_dossier_restore
from tests.conftest import versioned_draft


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
