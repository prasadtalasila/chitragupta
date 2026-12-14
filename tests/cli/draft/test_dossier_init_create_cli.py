import json

import pytest

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import _init_prepare
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.refusals import UsageRefused


@pytest.fixture
def target(isolated_config):
    return config.DRAFTS_DIR / "x" / "survey.md"


def prepare_file(tmp_path, body):
    path = tmp_path / "prepare.json"
    path.write_text(json.dumps(body), encoding="utf-8")
    return str(path)


def test_init_title_human_output(target, capsys):
    code = dossier_cli.main(["init", str(target), "--genre", "survey", "--title", "Twins"])
    out = capsys.readouterr().out
    assert code == 0
    assert out.startswith(f"Created {target}.\nDossier: ")
    assert target.read_text(encoding="utf-8") == "# Twins\n"


def test_init_prepare_file(target, tmp_path):
    spec = prepare_file(
        tmp_path,
        {
            "scope": {
                "reader": "Engineers",
                "key_terms": ["twin"],
                "objections": [["too broad", "Intro"]],
            },
            "sections": [{"heading": "Intro", "brief": "b", "claims": ["c"], "queries": ["q"]}],
        },
    )
    code = dossier_cli.main(
        ["init", str(target), "--genre", "survey", "--title", "T", "--prepare", spec]
    )
    assert code == 0
    scope = (dossier_dir(target) / "scope.md").read_text(encoding="utf-8")
    assert "Engineers" in scope
    assert "too broad" in scope
    assert "## Intro" in (dossier_dir(target) / "outline.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    "body",
    [
        {"bogus": 1},
        {"scope": {"bogus": 1}},
        {"sections": [{"heading": "a", "brief": "", "claims": [], "queries": [], "bogus": 1}]},
        {"sections": [{"heading": "a"}]},
        ["not", "an", "object"],
        {"scope": []},
        {"sections": {}},
        {"scope": {"objections": [["only one"]]}},
        {"scope": {"objections": "x"}},
    ],
)
def test_init_unknown_prepare_key_is_usage_error(target, tmp_path, capsys, body):
    spec = prepare_file(tmp_path, body)
    code = dossier_cli.main(
        ["init", str(target), "--genre", "survey", "--title", "T", "--prepare", spec]
    )
    assert code == 2
    assert "[error] " in capsys.readouterr().err
    assert not target.exists()


def test_prepare_unreadable_or_invalid_json_is_usage_error(tmp_path):
    with pytest.raises(UsageRefused):
        _init_prepare.load(str(tmp_path / "missing.json"))
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    with pytest.raises(UsageRefused):
        _init_prepare.load(str(bad))


def test_prepare_none_is_empty():
    assert _init_prepare.load(None) == (None, None)


@pytest.mark.parametrize("extra", [["--topic", "x"], ["--style-like", "other.md"]])
def test_init_topic_without_title_is_usage_error(target, capsys, extra):
    code = dossier_cli.main(["init", str(target), "--genre", "survey", *extra])
    assert code == 2
    assert "[error] " in capsys.readouterr().err


def test_init_prepare_without_title_is_usage_error(target, tmp_path, capsys):
    spec = prepare_file(tmp_path, {"scope": {"reader": "r"}})
    code = dossier_cli.main(["init", str(target), "--genre", "survey", "--prepare", spec])
    assert code == 2


def test_init_json_matches_payload(target, capsys):
    code = dossier_cli.main(
        ["init", str(target), "--genre", "survey", "--title", "T", "--topic", "x", "--json"]
    )
    data = json.loads(capsys.readouterr().out)
    assert code == 0
    assert data["draft_created"] == str(target)
    assert data["created"][0] == "survey.md"
    assert dossier.dossier_dir(target).is_dir()


@pytest.mark.parametrize(
    "body",
    [
        {"scope": {"claims": "x"}},
        {"scope": {"key_terms": "abc"}},
        {"scope": {"key_terms": [1]}},
        {"scope": {"reader": 5}},
        {"scope": {"objections": [["a", 1]]}},
        {"sections": [{"heading": 5, "brief": "", "claims": [], "queries": []}]},
        {"sections": [{"heading": "a", "brief": 1, "claims": [], "queries": []}]},
        {"sections": [{"heading": "a", "brief": "", "claims": "one claim", "queries": []}]},
        {"sections": [{"heading": "a", "brief": "", "claims": [1], "queries": []}]},
        {"sections": [{"heading": "a", "brief": "", "claims": [], "queries": "q"}]},
        {"sections": ["a"]},
    ],
)
def test_prepare_wrong_value_types_are_usage_errors_and_write_nothing(
    target, tmp_path, capsys, body
):
    spec = prepare_file(tmp_path, body)
    code = dossier_cli.main(
        ["init", str(target), "--genre", "survey", "--title", "T", "--prepare", spec]
    )
    assert code == 2
    assert "[error] " in capsys.readouterr().err
    assert not target.parent.exists()


def test_prepare_is_not_read_when_title_is_missing(target, tmp_path, monkeypatch, capsys):
    def fail(path):
        raise AssertionError("read")

    monkeypatch.setattr("chitragupta.core.draft.dossier._init_style.load_prepare", fail)
    code = dossier_cli.main(
        ["init", str(target), "--genre", "survey", "--prepare", str(tmp_path / "missing.json")]
    )
    assert code == 2
    assert "need --title" in capsys.readouterr().err


@pytest.mark.parametrize("language", ["British English"])
def test_prepare_bad_language_is_a_clean_error_and_writes_nothing(
    target, tmp_path, capsys, language
):
    spec = prepare_file(tmp_path, {"scope": {"language": language}})
    code = dossier_cli.main(
        ["init", str(target), "--genre", "survey", "--title", "T", "--prepare", spec]
    )
    assert code != 0
    assert "BCP-47" in capsys.readouterr().err
    assert not target.parent.exists()
    assert not dossier_dir(target).exists()


@pytest.mark.parametrize(("field", "value"), [("covers", "ok\n## Heading"), ("reader", "a <!-- b")])
def test_prepare_scope_text_that_breaks_scope_md_is_a_clean_error(
    target, tmp_path, capsys, field, value
):
    spec = prepare_file(tmp_path, {"scope": {field: value}})
    code = dossier_cli.main(
        ["init", str(target), "--genre", "survey", "--title", "T", "--prepare", spec]
    )
    assert code != 0
    assert f"{field} cannot hold" in capsys.readouterr().err
    assert not target.parent.exists()


def test_an_empty_language_in_prepare_settles_later(target, tmp_path):
    from chitragupta.core.draft.dossier._steps import steps_entry
    from chitragupta.core.draft.style_language import language_of

    spec = prepare_file(tmp_path, {"scope": {"language": ""}})
    code = dossier_cli.main(
        ["init", str(target), "--genre", "survey", "--title", "T", "--prepare", spec]
    )
    assert code == 0
    assert language_of(target) is None
    stage = next(item for item in steps_entry(target)["stages"] if item["id"] == "scope")
    assert stage["filled"] is False


@pytest.mark.parametrize(
    "body",
    [
        {"scope": {"language": "xx_bad"}},
        {"scope": {"reader": "## heading"}},
        {"sections": [{"heading": "", "brief": "", "claims": [], "queries": []}]},
    ],
)
def test_a_bad_scope_field_in_prepare_exits_2(target, tmp_path, capsys, body):
    spec = prepare_file(tmp_path, body)
    code = dossier_cli.main(
        ["init", str(target), "--genre", "survey", "--title", "T", "--prepare", spec]
    )
    assert code == 2
    assert "--prepare" in capsys.readouterr().err
    assert not target.exists()
    assert not dossier_dir(target).exists()
