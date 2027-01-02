import json
from typing import Annotated, Any, Literal, NotRequired, Required, TypedDict

import pytest

from chitragupta.cli import param_spec
from chitragupta.core import envelope, results
from chitragupta.core.review import AidEnvelope
from chitragupta.webapp import api_shapes
from scripts import gen_schemas
from scripts.gen_schemas import Untyped, Walker


class Row(TypedDict):
    name: str
    count: int | None


class Documented(TypedDict):
    """One line
    and another."""

    score: float


class Loose(TypedDict, total=False):
    flag: bool
    rows: list[Row]


class Marked(TypedDict):
    lines: list[Annotated[str, results.PRE_RENDERED]]


class Payload(envelope.Envelope, results.Noted):
    view: Literal["one"]
    rows: list[Row]


class AidPayload(AidEnvelope, results.Noted):
    items: list[str]


class Event(TypedDict):
    detail: str
    kind: Literal["seen"]


class Shadow(TypedDict):
    other: str


class Untidy(envelope.Envelope, results.Noted):
    rows: list[dict]


def build_untidy() -> Untidy:
    raise NotImplementedError


Shadow.__name__ = "Row"


@pytest.fixture(scope="module")
def loaded():
    gen_schemas.load()


class TestLiteral:
    def test_one_value_is_a_const_with_its_type(self):
        assert gen_schemas.literal(("a",)) == {"const": "a", "type": "string"}

    def test_several_values_are_an_enum(self):
        assert gen_schemas.literal((1, 2)) == {"enum": [1, 2], "type": "integer"}

    @pytest.mark.parametrize("values", [("a", 1), (1.5j,)])
    def test_mixed_or_non_json_values_are_refused(self, values):
        with pytest.raises(TypeError, match="Literal"):
            gen_schemas.literal(values)


class TestSchema:
    @pytest.mark.parametrize(
        ("hint", "expected"),
        [
            (str, {"type": "string"}),
            (int, {"type": "integer"}),
            (float, {"type": "number"}),
            (bool, {"type": "boolean"}),
            (type(None), {"type": "null"}),
            (list[str], {"type": "array", "items": {"type": "string"}}),
            (dict[str, int], {"type": "object", "additionalProperties": {"type": "integer"}}),
            (str | None, {"anyOf": [{"type": "string"}, {"type": "null"}]}),
            (Literal["x", "y"], {"enum": ["x", "y"], "type": "string"}),
            (NotRequired[int], {"type": "integer"}),
            (Required[int], {"type": "integer"}),
        ],
    )
    def test_each_json_type(self, hint, expected):
        assert Walker().schema(hint) == expected

    def test_a_pre_rendered_field_carries_the_markers_description(self):
        assert Walker().schema(Annotated[str, results.PRE_RENDERED]) == {
            "type": "string",
            "description": results.PRE_RENDERED,
        }

    def test_other_annotated_metadata_is_refused(self):
        with pytest.raises(TypeError, match="Annotated"):
            Walker().schema(Annotated[str, "something else"])

    @pytest.mark.parametrize("hint", [tuple[int, str], tuple[int, ...], dict[int, str], set, bytes])
    def test_a_type_with_no_json_form_is_refused(self, hint):
        with pytest.raises(TypeError, match="No JSON Schema"):
            Walker().schema(hint)

    def test_a_pair_of_one_type_is_a_list_of_two(self):
        two = {"type": "array", "items": {"type": "integer"}, "minItems": 2, "maxItems": 2}
        assert Walker().schema(tuple[int, int]) == two

    @pytest.mark.parametrize("hint", [list, dict, Any, object])
    def test_an_untyped_region_allows_anything(self, hint):
        assert Walker().schema(hint) == {}

    @pytest.mark.parametrize("hint", [list, dict, Any, object, list[dict[str, Any]]])
    def test_strict_mode_refuses_an_untyped_region(self, hint):
        with pytest.raises(Untyped):
            Walker(strict=True).schema(hint)

    def test_a_typeddict_is_a_ref_to_its_closed_definition(self):
        walker = Walker()
        assert walker.schema(Row) == {"$ref": "#/$defs/Row"}
        assert walker.defs == {
            "Row": {
                "title": "Row",
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "count": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
                },
                "required": ["name", "count"],
                "additionalProperties": False,
            }
        }

    def test_a_definition_used_twice_is_defined_once(self):
        walker = Walker()
        walker.schema(list[Row])
        walker.schema(Loose)
        assert sorted(walker.defs) == ["Loose", "Row"]

    def test_two_definitions_under_one_name_are_refused(self):
        walker = Walker()
        walker.schema(Row)
        with pytest.raises(ValueError, match="'Row'"):
            walker.schema(Shadow)

    def test_one_type_composed_two_ways_under_one_name_is_refused(self):
        walker = Walker()
        walker.define(Event, line=True)
        with pytest.raises(ValueError, match="'Event'"):
            walker.define(Event)


class TestObject:
    def test_a_docstring_is_its_description_on_one_line(self):
        assert Walker().object(Documented)["description"] == "One line and another."

    def test_no_required_key_leaves_required_out(self):
        assert "required" not in Walker().object(Loose)

    def test_a_marked_field_keeps_its_description_inside_the_list(self):
        found = Walker().object(Marked)["properties"]["lines"]
        assert found["items"]["description"] == results.PRE_RENDERED

    def test_a_document_names_its_verb_as_a_const_and_ends_with_notes(self):
        found = Walker().object(Payload, verb="corpus ledger")
        assert list(found["properties"]) == ["verb", "command", "version", "view", "rows", "notes"]
        assert found["properties"]["verb"] == {"const": "corpus ledger", "type": "string"}
        assert found["required"] == list(found["properties"])

    def test_an_aids_document_opens_with_the_aid_envelope(self):
        found = Walker().object(AidPayload, verb="review agenda")
        assert list(found["properties"]) == [
            "notice",
            "aid",
            "verb",
            "draft",
            "command",
            "version",
            "draft_digest",
            "items",
            "notes",
        ]

    def test_a_hidden_key_is_neither_a_property_nor_required(self):
        found = Walker().object(Payload, verb="corpus ledger", hidden=("rows",))
        assert "rows" not in found["properties"]
        assert "rows" not in found["required"]

    def test_a_line_opens_with_kind(self):
        found = Walker().object(Event, line=True)
        assert list(found["properties"]) == ["kind", "detail"]

    def test_a_given_kind_is_prepended_as_a_required_const(self):
        found = Walker().object(envelope.Envelope, verb="corpus sync", kind="start")
        assert list(found["properties"]) == ["kind", "verb", "command", "version"]
        assert found["properties"]["kind"] == {"const": "start", "type": "string"}
        assert found["required"][0] == "kind"

    def test_without_a_verb_the_declared_order_stands(self):
        assert list(Walker().object(results.RefusalDocument)["properties"]) == [
            "verb",
            "command",
            "version",
            "refusal",
            "notes",
        ]


class TestDocument:
    def test_a_single_payload_is_the_root_object(self, loaded):
        found = gen_schemas.document("doctor")
        assert list(found)[:5] == ["$schema", "$id", "title", "type", "properties"]
        assert found["$id"] == "urn:chitragupta:schema:doctor"
        assert found["title"] == "DoctorPayload"
        assert found["$schema"] == gen_schemas.DIALECT

    def test_a_union_is_titled_by_its_builder(self, loaded):
        found = gen_schemas.document("corpus ledger")
        assert found["title"] == "LedgerPayload"
        assert len(found["anyOf"]) == 6
        assert list(found["$defs"]) == sorted(found["$defs"])

    def test_two_builders_whose_name_is_a_members_are_titled_document(self, loaded):
        found = gen_schemas.document("review agenda")
        assert found["title"] == "AgendaDocument"
        assert [ref["$ref"] for ref in found["anyOf"]] == [
            "#/$defs/AgendaPayload",
            "#/$defs/AgendaRecheckPayload",
        ]

    def test_a_json_lines_verb_describes_one_line_of_each_kind(self, loaded):
        found = gen_schemas.document("corpus sync")
        refs = [ref["$ref"].rsplit("/", 1)[1] for ref in found["anyOf"]]
        assert found["title"] == "SyncLine"
        assert refs[0] == "StartLine"
        assert refs[-3:] == ["ResultLine", "RefusalLine", "ErrorLine"]
        assert refs.count("Interrupted") == 1
        kinds = [found["$defs"][name]["properties"]["kind"] for name in refs]
        assert all(list(found["$defs"][name]["properties"])[0] == "kind" for name in refs)
        assert {"const": "result", "type": "string"} in kinds

    def test_a_key_its_module_does_not_print_is_left_out(self, loaded):
        assert "redline" not in gen_schemas.document("draft diff")["properties"]
        assert "requested" not in gen_schemas.document("draft tldr show")["properties"]

    def test_the_same_key_is_kept_by_a_verb_that_does_not_declare_it_hidden(self, loaded):
        assert "draft" in gen_schemas.document("draft dossier snapshot")["properties"]

    def test_strict_mode_refuses_an_untyped_verb(self, loaded, monkeypatch):
        monkeypatch.setitem(results.REGISTRY, "untidy", [build_untidy])
        with pytest.raises(Untyped):
            gen_schemas.document("untidy", strict=True)


class TestRender:
    def test_every_file_is_indented_json_with_a_final_newline(self, loaded):
        rendered = gen_schemas.render()
        for path, text in rendered.items():
            assert path.endswith(gen_schemas.SUFFIX)
            assert text.endswith("}\n")
            assert json.loads(text)["$id"] == gen_schemas.URN + path.removesuffix(
                gen_schemas.SUFFIX
            )

    def test_it_holds_every_verb_the_refusal_the_routes_and_the_agent_event(self, loaded):
        rendered = gen_schemas.render()
        apis = len(api_shapes.SHAPES) + len(api_shapes.LOOSE)
        assert len(rendered) == len(results.REGISTRY) + 4 + apis
        assert "api/confirm.schema.json" in rendered
        assert "api/authored.schema.json" in rendered
        assert "webapp.schema.json" in rendered
        assert "webapp/job-event.schema.json" in rendered
        assert "api/job.schema.json" in rendered
        assert "api/agent-prompt.schema.json" in rendered
        assert "api/agent-approval.schema.json" in rendered
        assert "api/agent-scope.schema.json" in rendered
        assert "api/agent-rollback.schema.json" in rendered
        assert "refusal.schema.json" in rendered
        assert "api/status.schema.json" in rendered
        assert "webapp/agent-event.schema.json" in rendered
        assert "api/paper.schema.json" in rendered
        assert "api/refusal.schema.json" in rendered
        assert "webapp/paper.schema.json" not in rendered
        assert "draft/dossier/acronyms-suggest.schema.json" in rendered

    def test_two_runs_give_the_same_text(self, loaded):
        assert gen_schemas.render() == gen_schemas.render()

    def test_the_agent_event_is_one_closed_shape_per_kind(self, loaded):
        found = json.loads(gen_schemas.render()["webapp/agent-event.schema.json"])
        kinds = [found["$defs"][ref["$ref"].rsplit("/", 1)[1]] for ref in found["anyOf"]]
        assert [kind["properties"]["kind"]["const"] for kind in kinds] == [
            "session",
            "models",
            "prompt",
            "text",
            "command",
            "approval",
            "answered",
            "result",
            "refusal",
            "turn_end",
            "error",
            "gate",
            "rollback",
            "feedback",
            "summary",
            "rewrite",
            "reading",
            "closed",
        ]
        for kind in kinds:
            assert kind["additionalProperties"] is False
            assert kind["required"][:3] == ["kind", "seq", "agent"]

    def test_the_paper_is_closed_and_names_its_two_sources(self, loaded):
        found = json.loads(gen_schemas.render()["api/paper.schema.json"])
        assert found["title"] == "PaperPayload"
        assert found["additionalProperties"] is False
        assert found["properties"]["source"] == {
            "anyOf": [{"enum": ["docling", "pages"], "type": "string"}, {"type": "null"}]
        }
        passage = found["$defs"]["PaperPassage"]
        assert passage["required"] == ["page", "label", "text", "quotable"]
        assert passage["additionalProperties"] is False

    def test_a_routes_bare_refusal_is_closed_and_holds_only_the_refusal(self, loaded):
        found = json.loads(gen_schemas.render()["api/refusal.schema.json"])
        assert found["title"] == "RouteRefusal"
        assert found["required"] == ["refusal"]
        assert found["additionalProperties"] is False
        assert found["properties"]["refusal"] == {"$ref": "#/$defs/RouteRefusalBody"}

    @pytest.mark.parametrize(
        "name", ["refusal", "corpus/sync", "enrich", "draft/book/assemble", "api/refusal"]
    )
    def test_only_the_webapps_own_refusal_may_carry_a_reason_of_the_webapp(self, loaded, name):
        defs = json.loads(gen_schemas.render()[f"{name}.schema.json"])["$defs"]
        body = "RouteRefusalBody" if name == "api/refusal" else "RefusalBody"
        reasons = set(defs[body]["properties"]["reason"]["enum"])
        assert reasons >= {"refused", "conflict"}
        webapps = {"busy", "queue_full", "changed"}
        assert reasons & webapps == (webapps if name == "api/refusal" else set())

    def test_the_refusal_names_no_particular_verb(self, loaded):
        found = json.loads(gen_schemas.render()["refusal.schema.json"])
        assert found["properties"]["verb"] == {"type": "string"}


class TestParameters:
    def test_there_is_one_spec_per_leaf_beside_its_schema(self, loaded):
        found = gen_schemas.parameters()
        expected = sorted(
            "/".join(leaf.split()) + gen_schemas.PARAMS for leaf in param_spec.leaves()
        )
        assert sorted(found) == expected
        assert "draft/gate.params.json" in found
        assert "draft/dossier/acronyms-suggest.params.json" in found
        assert "webapp.params.json" in found

    def test_each_is_indented_json_with_a_final_newline_holding_its_leafs_spec(self, loaded):
        found = gen_schemas.parameters()
        text = found["corpus/ledger.params.json"]
        assert text == json.dumps(param_spec.spec("corpus ledger"), indent=2) + "\n"
        assert all(text.endswith("}\n") for text in found.values())

    def test_the_files_are_the_schemas_and_the_specs(self, loaded):
        assert gen_schemas.files() == {
            **gen_schemas.render(),
            **gen_schemas.parameters(),
            **gen_schemas.views(),
        }


class TestWrite:
    def test_it_writes_every_file_and_removes_a_stale_one(self, loaded, tmp_path):
        stale = tmp_path / "corpus" / "gone.schema.json"
        stale.parent.mkdir()
        stale.write_text("{}\n", encoding="utf-8")
        stale_spec = tmp_path / "corpus" / "gone.params.json"
        stale_spec.write_text("{}\n", encoding="utf-8")
        kept = tmp_path / "README.md"
        kept.write_text("kept\n", encoding="utf-8")
        written = gen_schemas.write(tmp_path)
        assert not stale.exists()
        assert not stale_spec.exists()
        assert kept.exists()
        expected = gen_schemas.files()
        assert written == list(expected)
        for path, text in expected.items():
            assert tmp_path.joinpath(*path.split("/")).read_bytes() == text.encode("utf-8")

    def test_main_writes_under_root_and_says_how_many(self, monkeypatch, tmp_path, capsys):
        monkeypatch.setattr(gen_schemas, "ROOT", tmp_path)
        assert gen_schemas.main() == 0
        schemas = len(list(tmp_path.rglob("*" + gen_schemas.SUFFIX)))
        specs = len(list(tmp_path.rglob("*" + gen_schemas.PARAMS)))
        assert capsys.readouterr().out == (
            f"wrote {schemas} schemas and {specs} parameter specs under {tmp_path}\n"
        )

    def test_a_second_run_keeps_every_file_byte_for_byte(self, loaded, tmp_path):
        gen_schemas.write(tmp_path)
        first = {path: path.read_bytes() for path in tmp_path.rglob("*.json")}
        gen_schemas.write(tmp_path)
        assert {path: path.read_bytes() for path in tmp_path.rglob("*.json")} == first
