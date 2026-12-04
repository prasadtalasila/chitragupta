import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import _argument, _glossary

EMPTY = _argument.ArgumentFields(None, None, None, (), ())


@pytest.fixture
def draft(isolated_config):
    path = config.DRAFTS_DIR / "topic" / "d.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# D\n", encoding="utf-8")
    dossier.init(path, "survey")
    return path


def scope_path(draft):
    return dossier.dossier_dir(draft) / "scope.md"


def put_after_bullets(draft, block):
    path = scope_path(draft)
    text = path.read_text(encoding="utf-8")
    head, _, tail = text.partition("- problem.condition:")
    _, _, rest = tail.partition("## Reader")
    path.write_text(f"{head}{block}\n\n## Reader{rest}", encoding="utf-8")


def test_init_writes_the_five_empty_fields(draft):
    lines = scope_path(draft).read_text(encoding="utf-8").splitlines()
    for key in ("problem.condition", "problem.consequence", "question", "key_terms", "objections"):
        assert f"- {key}:" in lines


def test_empty_fields_read_as_empty(draft):
    assert _argument.argument_fields(draft) == EMPTY


def test_filled_fields_are_returned(draft):
    put_after_bullets(
        draft,
        "- problem.condition: a twin drifts from its plant\n"
        "- problem.consequence: operators stop trusting it\n"
        "- question: how soon can drift be seen?\n"
        "- key_terms:\n  - drift\n  - digital shadow\n"
        "- objections:\n  - latency hides drift -> Limits\n  - cost",
    )
    fields = _argument.argument_fields(draft)
    assert fields.condition == "a twin drifts from its plant"
    assert fields.consequence == "operators stop trusting it"
    assert fields.question == "how soon can drift be seen?"
    assert fields.key_terms == ("drift", "digital shadow")
    assert fields.objections == (
        _argument.Objection("latency hides drift", "Limits"),
        _argument.Objection("cost", ""),
    )


def test_a_comma_list_on_one_line_is_split(draft):
    put_after_bullets(draft, "- key_terms: drift, digital shadow ,")
    assert _argument.argument_fields(draft).key_terms == ("drift", "digital shadow")


def test_an_old_scope_without_the_bullets_reads_as_empty(draft):
    scope_path(draft).write_text("# Scope\n\n- genre: survey\n", encoding="utf-8")
    assert _argument.argument_fields(draft) == EMPTY


def test_no_scope_reads_as_empty(draft):
    scope_path(draft).unlink()
    assert _argument.argument_fields(draft) == EMPTY


def test_no_dossier_reads_as_empty(tmp_path):
    assert _argument.argument_fields(tmp_path / "outside.md") == EMPTY


def test_bullets_after_the_header_block_are_not_read(draft):
    path = scope_path(draft)
    path.write_text(path.read_text(encoding="utf-8") + "\n- key_terms: stray\n", encoding="utf-8")
    assert _argument.argument_fields(draft).key_terms == ()


def test_the_glossary_parser_ignores_the_new_bullets(draft):
    put_after_bullets(draft, "- key_terms:\n  - drift\n- objections:\n  - a -> B")
    assert _glossary.glossary_entries(draft) == []
    assert _glossary.glossary_problems(draft) == []
