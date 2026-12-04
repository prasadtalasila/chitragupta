"""Writes `assets/schemas/`, one JSON Schema per `--json` document, from the
core's `TypedDict`s (#1276), and beside it one parameter spec per leaf
command, from its parser (#1269). Run from the repository root:

    python -m scripts.gen_schemas

Standard library only and deterministic: the files are committed, and
tests/test_schemas_current.py fails when they differ from a fresh run.
"""

import functools
import importlib
import json
import pkgutil
import sys
import types
import typing
from pathlib import Path
from typing import Any

import chitragupta.core
from chitragupta.cli import param_spec
from chitragupta.core import envelope, events, results, review, webapp_runtime
from chitragupta.core.draft.paper_passages import PaperPayload
from chitragupta.webapp._jobs_events import CurrentJob, RunnerEvent
from chitragupta.webapp._routes import write_views
from chitragupta.webapp._routes.read_views import VIEWS
from chitragupta.webapp._status import StatusPayload
from chitragupta.webapp.agent.events import AgentEvent
from chitragupta.webapp.agent import replies

ROOT = Path(__file__).resolve().parents[1] / "assets" / "schemas"
DIALECT = "https://json-schema.org/draft/2020-12/schema"
URN = "urn:chitragupta:schema:"
SUFFIX = ".schema.json"
PARAMS = ".params.json"
REFUSAL = "refusal"
STATUS = "api/status"
AGENT_EVENT = "webapp/agent-event"
JOB_EVENT = "webapp/job-event"
JOB = "api/job"
AGENT_PROMPT = "api/agent-prompt"
AGENT_APPROVAL = "api/agent-approval"
AGENT_SCOPE = "api/agent-scope"
AGENT_ROLLBACK = "api/agent-rollback"
PAPER = "api/paper"
ROUTE_REFUSAL = "api/refusal"
WEBAPP = webapp_runtime.VERB
READ_VIEWS = "webapp/read-views.json"
WRITE_VIEWS = "webapp/write-views.json"

PLAIN = {str: "string", int: "integer", float: "number", bool: "boolean", type(None): "null"}
# A bare container says nothing true about its value: `discover` prints a
# dict under a bare `list`.
UNTYPED = (list, dict, Any, object)

# A builder module's keys that its command's `--json` does not print.
HIDDEN = "NOT_YET_PRINTED"
VERB = "verb"
KIND = "kind"


class Untyped(TypeError):
    pass


def load() -> None:
    # Importing every core module is what fills `results.REGISTRY`.
    for found in pkgutil.walk_packages(chitragupta.core.__path__, "chitragupta.core."):
        importlib.import_module(found.name)


@functools.cache
def aid_head() -> tuple[str, ...]:
    env = envelope.envelope(VERB, "command")
    return tuple(review.placed(env, review.envelope(Path("draft"), "aid", "command")))


def literal(values: tuple) -> dict:
    kinds = {PLAIN.get(type(value)) for value in values}
    if len(kinds) != 1 or None in kinds:
        raise TypeError(f"A Literal mixes types or holds a non-JSON value: {values!r}")
    if len(values) == 1:
        return {"const": values[0], "type": kinds.pop()}
    return {"enum": list(values), "type": kinds.pop()}


def order(hints: dict, *, document: bool = False, line: bool = False) -> list[str]:
    """A document's keys as `--json` prints them (#1275 B3): the envelope,
    the payload's own keys, `notes` last; a JSON Lines line opens with `kind`."""
    if line:
        return [KIND, *(key for key in hints if key != KIND)]
    if not document:
        return list(hints)
    head = aid_head() if set(aid_head()) <= set(hints) else tuple(envelope.Envelope.__annotations__)
    tail = [results.NOTES] if results.NOTES in hints else []
    return [*head, *(key for key in hints if key not in head and key not in tail), *tail]


class Walker:
    def __init__(self, *, strict: bool = False) -> None:
        self.strict = strict
        self.defs: dict[str, dict] = {}
        self.sources: dict[str, tuple] = {}

    def schema(self, hint: Any) -> dict:
        origin = typing.get_origin(hint)
        if origin is not None:
            return self._generic(origin, typing.get_args(hint))
        if typing.is_typeddict(hint):
            return self.define(hint)
        if hint in PLAIN:
            return {"type": PLAIN[hint]}
        if hint not in UNTYPED:
            raise TypeError(f"No JSON Schema for {hint!r}")
        if self.strict:
            raise Untyped(f"Untyped: {hint!r}")
        return {}

    def _generic(self, origin: Any, args: tuple) -> dict:
        if origin is typing.Annotated:
            if list(args[1:]) != [results.PRE_RENDERED]:
                raise TypeError(f"Unknown Annotated metadata: {args[1:]!r}")
            return {**self.schema(args[0]), "description": results.PRE_RENDERED}
        if origin in (typing.NotRequired, typing.Required):
            return self.schema(args[0])
        if origin in (typing.Union, types.UnionType):
            return {"anyOf": [self.schema(arg) for arg in args]}
        if origin is typing.Literal:
            return literal(args)
        if origin is list:
            return {"type": "array", "items": self.schema(args[0])}
        if origin is dict and args[0] is str:
            return {"type": "object", "additionalProperties": self.schema(args[1])}
        raise TypeError(f"No JSON Schema for {origin!r}{list(args)!r}")

    def define(self, cls: Any, name: str | None = None, **shape: Any) -> dict:
        """`cls` in `$defs` under `name`, its own by default. Two different
        definitions under one name are refused, never renamed."""
        name = name or cls.__name__
        source = (cls, sorted(shape.items()))
        if self.sources.setdefault(name, source) != source:
            raise ValueError(f"Two definitions named {name!r} in one schema.")
        if name not in self.defs:
            self.defs[name] = {}
            self.defs[name] = {"title": name, **self.object(cls, **shape)}
        return {"$ref": f"#/$defs/{name}"}

    def object(
        self,
        cls: Any,
        *,
        verb: str | None = None,
        hidden: tuple = (),
        kind: str | None = None,
        line: bool = False,
    ) -> dict:
        """`cls` closed; with `verb`, as `--json` prints it, `verb` a const;
        with `kind`, as a JSON Lines line of that kind."""
        hints = typing.get_type_hints(cls, include_extras=True)
        keys = order(hints, document=verb is not None, line=line)
        keys = [key for key in keys if key not in hidden]
        properties = {key: self.schema(hints[key]) for key in keys}
        if verb is not None and VERB in properties:
            properties[VERB] = literal((verb,))
        required = [key for key in keys if key in cls.__required_keys__]
        if kind is not None:
            properties, required = {KIND: literal((kind,)), **properties}, [KIND, *required]
        found: dict = {"type": "object"}
        if cls.__doc__:
            found["description"] = " ".join(cls.__doc__.split())
        found["properties"] = properties
        if required:
            found["required"] = required
        found["additionalProperties"] = False
        return found


def hidden(build: Any, cls: Any) -> tuple[str, ...]:
    declared = typing.get_type_hints(cls)
    listed = getattr(sys.modules[build.__module__], HIDDEN, ())
    return tuple(key for key in listed if key in declared)


def members(build: Any) -> list:
    returned = typing.get_type_hints(build)["return"]
    return list(typing.get_args(returned)) or [returned]


def camel(build: Any) -> str:
    return "".join(word.capitalize() for word in build.__name__.removeprefix("build_").split("_"))


def assemble(path: str, title: str, body: dict, walker: Walker) -> dict:
    head = {"$schema": DIALECT, "$id": URN + path, "title": title}
    tail = {"$defs": dict(sorted(walker.defs.items()))} if walker.defs else {}
    return {**head, **body, **tail}


def lines(verb: str, walker: Walker) -> list[dict]:
    (build,) = results.REGISTRY[verb]
    (payload,) = members(build)
    unprinted = hidden(build, payload)
    found = [
        walker.define(envelope.Envelope, "StartLine", verb=verb, kind="start"),
        *(walker.define(event, line=True) for event in typing.get_args(results.EVENTS[verb])),
        walker.define(payload, "ResultLine", verb=verb, kind="result", hidden=unprinted),
        walker.define(results.RefusalDocument, "RefusalLine", verb=verb, kind="refusal"),
        walker.define(events.Interrupted, line=True),
        walker.define(results.ErrorLine, line=True),
    ]
    return list({ref["$ref"]: ref for ref in found}.values())


def document(verb: str, *, strict: bool = False) -> dict:
    """What `<verb> --json` prints, or one line of it for a JSON Lines verb."""
    walker, path = Walker(strict=strict), "/".join(verb.split())
    builders = results.REGISTRY[verb]
    if verb in results.EVENTS:
        return assemble(path, camel(builders[0]) + "Line", {"anyOf": lines(verb, walker)}, walker)
    shapes = [(build, cls) for build in builders for cls in members(build)]
    if len(shapes) == 1:
        ((build, cls),) = shapes
        body = walker.object(cls, verb=verb, hidden=hidden(build, cls))
        return assemble(path, cls.__name__, body, walker)
    refs = [walker.define(cls, verb=verb, hidden=hidden(build, cls)) for build, cls in shapes]
    title = camel(builders[0]) + "Payload"
    if title in walker.defs:
        title = title.removesuffix("Payload") + "Document"
    return assemble(path, title, {"anyOf": refs}, walker)


def plain(path: str, cls: Any) -> dict:
    walker = Walker(strict=True)
    return assemble(path, cls.__name__, walker.object(cls), walker)


def unregistered(verb: str, cls: Any) -> dict:
    """A `--json` document whose verb `results.REGISTRY` does not hold."""
    walker = Walker(strict=True)
    return assemble(verb, cls.__name__, walker.object(cls, verb=verb), walker)


def union(path: str, title: str, hint: Any) -> dict:
    walker = Walker(strict=True)
    refs = [walker.define(cls) for cls in typing.get_args(hint)]
    return assemble(path, title, {"anyOf": refs}, walker)


def render() -> dict[str, str]:
    """Every file's path under `assets/schemas/` and its text."""
    found = {"/".join(verb.split()): document(verb) for verb in results.REGISTRY}
    found[REFUSAL] = plain(REFUSAL, results.RefusalDocument)
    found[STATUS] = plain(STATUS, StatusPayload)
    found[AGENT_EVENT] = union(AGENT_EVENT, "AgentEvent", AgentEvent)
    found[JOB_EVENT] = union(JOB_EVENT, "RunnerEvent", RunnerEvent)
    found[JOB] = plain(JOB, CurrentJob)
    found[AGENT_PROMPT] = plain(AGENT_PROMPT, replies.PromptAccepted)
    found[AGENT_APPROVAL] = plain(AGENT_APPROVAL, replies.ApprovalAnswered)
    found[AGENT_SCOPE] = plain(AGENT_SCOPE, replies.ScopeChosen)
    found[AGENT_ROLLBACK] = plain(AGENT_ROLLBACK, replies.RolledBack)
    found[PAPER] = plain(PAPER, PaperPayload)
    found[ROUTE_REFUSAL] = plain(ROUTE_REFUSAL, results.RouteRefusal)
    found[WEBAPP] = unregistered(WEBAPP, webapp_runtime.WebappPayload)
    return {path + SUFFIX: text(schema) for path, schema in sorted(found.items())}


def text(found: dict | list) -> str:
    return json.dumps(found, indent=2, ensure_ascii=False) + "\n"


def parameters() -> dict[str, str]:
    """Every leaf's parameter spec, at its schema's path."""
    return {
        "/".join(leaf.split()) + PARAMS: text(spec) for leaf, spec in param_spec.specs().items()
    }


def views() -> dict[str, str]:
    reads = [view.document() for view in VIEWS]
    return {READ_VIEWS: text(reads), WRITE_VIEWS: text(write_views.documents())}


def files() -> dict[str, str]:
    return {**render(), **parameters(), **views()}


def write(root: Path) -> list[str]:
    """Writes every file under `root` and removes any other schema or spec there."""
    rendered = files()
    for stale in sorted([*root.rglob("*" + SUFFIX), *root.rglob("*" + PARAMS)]):
        if stale.relative_to(root).as_posix() not in rendered:
            stale.unlink()
    for path, text in rendered.items():
        target = root.joinpath(*path.split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
    return list(rendered)


def main() -> int:
    load()
    written = write(ROOT)
    schemas = sum(path.endswith(SUFFIX) for path in written)
    specs = sum(path.endswith(PARAMS) for path in written)
    print(f"wrote {schemas} schemas and {specs} parameter specs under {ROOT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
