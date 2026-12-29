import importlib
import typing

from chitragupta.cli import config, corpus, draft, figure, profile
from chitragupta.cli import main as front
from chitragupta.cli.param_spec import _parser, leaves
from chitragupta.cli.review._registry import AIDS, VERBS

DROPPED_LAYERS = ("corpus", "draft", "review", "profile")


def verb_module(path):
    layer, *rest = path.split()
    if layer == "draft":
        return draft.VERBS[rest[0]][0]
    if layer == "review":
        return {**AIDS, **VERBS}[rest[0]][0]
    if layer == "corpus":
        return importlib.import_module(corpus.VERBS[rest[0]][0])
    if layer == "profile":
        return profile.VERBS[rest[0]][0]
    if layer == "figure":
        return figure.VERBS[rest[0]]
    if layer == "config":
        return config.VERBS[rest[0]]
    return importlib.import_module(front.CHOICES[layer][0])


def builders(path):
    module, mode = verb_module(path), path.split()[2:]
    built, renders = getattr(module, "BUILDS", {}), getattr(module, "RENDERS", {})
    if mode:
        return [(renders[mode[0]], built[mode[0]])] if mode[0] in built else []
    if hasattr(module, "BUILD"):
        return [(module.render_text, module.BUILD)]
    return [(renders[key], build) for key, build in built.items()]


def is_split(path):
    return bool(builders(path))


def builder_name(path):
    words = path.split()
    if words[0] in DROPPED_LAYERS:
        words = words[1:]
    return "build_" + "_".join(word.replace("-", "_") for word in words)


def names_follow_the_rule(path, functions):
    name = builder_name(path)
    return all(f.__name__ == name or f.__name__.startswith(name + "_") for f in functions)


def render_takes_its_payload(render_text, build):
    hints = typing.get_type_hints(render_text)
    hints.pop("return", None)
    returned = typing.get_type_hints(build).get("return")
    return returned is not None and list(hints.values()) == [returned]
