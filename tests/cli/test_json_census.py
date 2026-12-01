import ast
import contextlib
import io
import json
import typing
from pathlib import Path

import pytest

from chitragupta.cli import main as front
from chitragupta.core import results
from tests.cli._census import _parser, builders, leaves

EXCLUDED = frozenset({"init", "install", "webapp"})

WITHOUT_JSON = frozenset(
    {
        "corpus sync",
        "draft dossier init",
        "draft dossier mark-revision",
        "draft dossier snapshot",
        "draft dossier stamp",
        "draft dossier sections",
        "draft dossier prune",
        "draft dossier outline",
        "draft dossier brief",
        "draft dossier set-language",
        "draft dossier acronyms-suggest",
        "draft dossier check-evidence",
        "draft dossier list",
        "draft dossier export",
        "draft dossier restore",
        "draft evidence",
        "draft render",
        "draft spec init",
        "draft spec show",
        "draft spec sign",
        "draft spec status",
        "draft spec seed",
        "draft unit accept",
        "draft registry build",
        "draft registry index",
        "draft registry check",
        "draft registry excerpt",
        "draft tldr write",
        "review verbatim overlap",
        "review verbatim locate",
        "enrich",
        "figure sync",
        "figure new",
        "figure look",
    }
)

NOT_ENVELOPED = WITHOUT_JSON

# `review figure`'s text reads `geometry_skipped` and `finding_figure`,
# which its --json document does not print (#1280's J left them hidden);
# `tldr show`'s reads `requested`, also hidden. `dossier status --json` is
# another view than its text, and `diff --json` prints the report, filed
# before its redline, which the text names.
NOT_ONE_DICT = frozenset({"review figure", "draft tldr show", "draft dossier status", "draft diff"})

ENVELOPE = {"verb", "command", "version", results.NOTES}


@pytest.fixture(scope="module")
def found():
    return leaves()


def _gate_prints_a_document():
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        front.main(["draft", "gate", "no-such-file.md", "--json"])
    return json.loads(out.getvalue())["verb"] == "draft gate"


def takes_json(path):
    if path == "draft gate":
        return _gate_prints_a_document()
    parser = _parser(path.split())
    return parser is not None and any("--json" in a.option_strings for a in parser._actions)


def test_every_leaf_but_the_excluded_and_the_listed_takes_json(found):
    assert {p for p in found if p not in EXCLUDED and not takes_json(p)} == WITHOUT_JSON


def test_every_leaf_but_the_excluded_and_the_listed_has_registered_builders(found):
    assert {p for p in found if p not in EXCLUDED and p not in results.REGISTRY} == NOT_ENVELOPED


def test_every_registered_verb_is_a_leaf(found):
    assert set(results.REGISTRY) <= set(found) - EXCLUDED


def test_a_leafs_builders_are_the_ones_registered_under_it(found):
    for path, registered in results.REGISTRY.items():
        assert [build for _, build in builders(path)] == registered, path


def _shapes(build):
    returned = typing.get_type_hints(build)["return"]
    return [set(typing.get_type_hints(shape)) for shape in typing.get_args(returned) or [returned]]


def test_every_registered_payload_declares_the_envelope_and_no_refusal(found):
    for path, registered in results.REGISTRY.items():
        for build in registered:
            for keys in _shapes(build):
                assert ENVELOPE <= keys, (path, build.__name__)
                assert "refusal" not in keys, (path, build.__name__)


def _same_dict_verbs():
    called = set()
    for path in Path(__file__).parent.rglob("test_*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and getattr(node.func, "id", None) == "assert_same_dict"
                and isinstance(node.args[0], ast.Constant)
            ):
                called.add(node.args[0].value)
    return called


def test_every_leaf_with_json_but_the_listed_renders_its_text_from_its_document(found):
    with_json = {p for p in found if p not in EXCLUDED | WITHOUT_JSON}
    assert with_json - _same_dict_verbs() == NOT_ONE_DICT
