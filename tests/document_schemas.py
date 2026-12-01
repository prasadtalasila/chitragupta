import copy
import functools
import inspect
import json
from collections.abc import Mapping
from types import FrameType

import pytest
from jsonschema import Draft202012Validator
from jsonschema.exceptions import best_match

from chitragupta.cli import _run
from scripts.gen_schemas import KIND, REFUSAL, ROOT, SUFFIX, VERB

# An aid adds these to its document after filing, so its `.json` lacks them.
FILED_LATER = ("written", "accepted_now")
PRINTING = "chitragupta.cli."
FIXTURE = "printed_documents"
LINE_WRITER = _run.write_line.__code__


def schema_path(verb: str):
    return ROOT.joinpath(*("/".join(verb.split()) + SUFFIX).split("/"))


def filed_form(schema: dict) -> dict:
    schema = copy.deepcopy(schema)
    members = [schema, *schema.get("anyOf", ())]
    for member in members:
        target = member
        if "$ref" in member:
            target = schema["$defs"][member["$ref"].rsplit("/", 1)[1]]
        for key in FILED_LATER:
            target.get("properties", {}).pop(key, None)
            if key in target.get("required", ()):
                target["required"].remove(key)
    return schema


@functools.cache
def validator(name: str, filed: bool = False) -> Draft202012Validator | None:
    path = schema_path(name)
    if not path.is_file():
        return None
    schema = json.loads(path.read_text(encoding="utf-8"))
    return Draft202012Validator(filed_form(schema) if filed else schema)


def schema_name(document: Mapping) -> str:
    if "refusal" in document and KIND not in document:
        return REFUSAL
    return str(document.get(VERB))


def mismatch(document: Mapping, name: str, *, filed: bool = False) -> str | None:
    check = validator(name, filed)
    label = document.get(VERB, name)
    if check is None:
        return f"{label}: no schema at {schema_path(name)}"
    error = best_match(check.iter_errors(document))
    if error is None:
        return None
    rule = "/".join(str(step) for step in error.absolute_schema_path)
    return f"{label}: at {error.json_path}: {error.message} (rule {error.validator!r} at {rule})"


def assert_matches_schema(document: Mapping, *, filed: bool = False) -> None:
    found = mismatch(document, schema_name(document), filed=filed)
    assert found is None, found


class Printed:
    def __init__(self) -> None:
        self.mismatches: list[str] = []
        self.checked: list[str] = []
        self.lines_of: str | None = None

    def see(self, document: Mapping, caller: FrameType) -> None:
        if caller.f_code is LINE_WRITER:
            self._line(document)
        elif VERB in document and caller.f_globals["__name__"].startswith(PRINTING):
            self._check(document, schema_name(document))

    def _line(self, document: Mapping) -> None:
        if document.get(KIND) == "start":
            self.lines_of = str(document.get(VERB))
        if self.lines_of is None:
            self.mismatches.append(f"a {document.get(KIND)!r} line printed before its start line")
            return
        self._check(document, self.lines_of)

    def _check(self, document: Mapping, name: str) -> None:
        self.checked.append(name)
        found = mismatch(document, name)
        if found is not None:
            self.mismatches.append(found)


def watching(printed: Printed, dumps):
    def checked_dumps(obj, *args, **kwargs):
        if isinstance(obj, Mapping):
            frame = inspect.currentframe()
            printed.see(obj, frame.f_back)
        return dumps(obj, *args, **kwargs)

    return checked_dumps


@pytest.fixture(autouse=True, name=FIXTURE)
def _printed_documents(monkeypatch):
    printed = Printed()
    monkeypatch.setattr(json, "dumps", watching(printed, json.dumps))
    return printed


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    result = yield
    printed = item.funcargs.get(FIXTURE)
    if printed is not None and printed.mismatches:
        raise AssertionError(
            "a printed document does not match its schema:\n" + "\n".join(printed.mismatches)
        )
    return result
