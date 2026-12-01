import json
import sys
import typing

import pytest

from chitragupta.core import results
from scripts import gen_schemas
from tests.cli._census import leaves
from tests.cli.test_json_census import EXCLUDED, JSON_LINES

NOT_YET_TYPED = frozenset(
    {
        "corpus discover",
        "draft dossier status",
        "draft figures",
        "draft registry excerpt",
        "draft spec align",
        "draft spec seed",
        "draft style",
        "enrich",
        "review agenda",
        "review digest",
        "review figure",
        "review verbatim recheck",
        "review verbatim scan",
    }
)

RESERVED = (gen_schemas.REFUSAL, gen_schemas.STATUS.split("/", maxsplit=1)[0])


@pytest.fixture(scope="module")
def rendered():
    gen_schemas.load()
    return {path: json.loads(text) for path, text in gen_schemas.render().items()}


def _path(verb):
    return "/".join(verb.split()) + gen_schemas.SUFFIX


def _shapes(schema):
    if "anyOf" not in schema:
        return [schema]
    return [schema["$defs"][ref["$ref"].rsplit("/", 1)[1]] for ref in schema["anyOf"]]


def _values(member, key):
    found = member["properties"].get(key, {})
    return [found["const"]] if "const" in found else found.get("enum")


def test_every_leaf_with_json_has_one_file_and_every_file_is_a_verbs_the_refusal_or_a_route(
    rendered,
):
    verbs = {_path(path) for path in leaves() if path not in EXCLUDED}
    others = {path for path in rendered if path not in verbs}
    assert set(results.REGISTRY) == {path for path in leaves() if path not in EXCLUDED}
    assert verbs <= set(rendered)
    assert others == {"refusal.schema.json", "api/status.schema.json"}


def test_no_leaf_is_named_like_a_file_that_is_not_a_verbs():
    assert [path for path in leaves() if path.split()[0] in RESERVED] == []


def test_each_schema_names_the_verb_its_file_is_for(rendered):
    for verb in results.REGISTRY:
        schema = rendered[_path(verb)]
        verbs = {
            member["properties"]["verb"]["const"]
            for member in _shapes(schema)
            if "verb" in member["properties"]
        }
        assert verbs == {verb}, verb


def test_every_verb_but_the_listed_is_fully_typed(rendered):
    untyped = set()
    for verb in results.REGISTRY:
        try:
            gen_schemas.document(verb, strict=True)
        except gen_schemas.Untyped:
            untyped.add(verb)
    assert untyped - NOT_YET_TYPED == set()


def test_no_listed_verb_is_fully_typed_already(rendered):
    stale = set()
    for verb in NOT_YET_TYPED:
        try:
            gen_schemas.document(verb, strict=True)
        except gen_schemas.Untyped:
            continue
        stale.add(verb)
    assert stale == set()


def test_every_member_of_a_union_carries_its_own_discriminator(rendered):
    for verb in results.REGISTRY:
        members = _shapes(rendered[_path(verb)])
        if len(members) == 1:
            continue
        key = "kind" if verb in results.EVENTS else "view"
        values = [_values(member, key) for member in members]
        assert None not in values, verb
        flat = [value for found in values for value in found]
        assert len(flat) == len(set(flat)), verb


def test_the_json_lines_verbs_and_only_they_declare_their_events():
    gen_schemas.load()
    assert set(results.EVENTS) == JSON_LINES
    for verb in JSON_LINES:
        assert typing.get_args(results.EVENTS[verb]), verb


def test_every_key_a_module_does_not_print_is_one_of_its_builders(rendered):
    for verb, builders in results.REGISTRY.items():
        for build in builders:
            hidden = getattr(sys.modules[build.__module__], gen_schemas.HIDDEN, ())
            declared = {
                key
                for other in results.REGISTRY.values()
                for found in other
                if found.__module__ == build.__module__
                for shape in gen_schemas.members(found)
                for key in typing.get_type_hints(shape)
            }
            assert set(hidden) <= declared, (verb, build.__module__)
