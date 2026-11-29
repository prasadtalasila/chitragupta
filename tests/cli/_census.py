import argparse
import contextlib
import importlib
import io
import typing

from chitragupta.cli import corpus, draft
from chitragupta.cli import main as front
from chitragupta.cli.command_help import HELP
from chitragupta.core.review._registry import AIDS

DROPPED_LAYERS = ("corpus", "draft", "review")


class _Caught(Exception):
    pass


def _parser(path):
    caught = []

    def grab(parser, file=None):
        caught.append(parser)
        raise _Caught

    with contextlib.ExitStack() as stack:
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
        stack.enter_context(contextlib.suppress(_Caught, SystemExit))
        real, argparse.ArgumentParser.print_help = argparse.ArgumentParser.print_help, grab
        stack.callback(setattr, argparse.ArgumentParser, "print_help", real)
        front.main([*path, "--help"])
    return caught[-1] if caught else None


def _walk(path, parser):
    subparsers = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    if not subparsers:
        return [" ".join(path)]
    return [
        leaf for name, sub in subparsers[0].choices.items() for leaf in _walk([*path, name], sub)
    ]


def leaves():
    found = []
    for name, (_, verbs) in HELP.items():
        for path in [[name, verb] for verb in verbs] or [[name]]:
            parser = _parser(path)
            found.extend(_walk(path, parser) if parser else [" ".join(path)])
    return found


def verb_module(path):
    layer, *rest = path.split()
    if layer == "draft":
        return draft.VERBS[rest[0]][0]
    if layer == "review":
        return AIDS[rest[0]][0]
    if layer == "corpus":
        return importlib.import_module(corpus.VERBS[rest[0]][0])
    if layer == "figure":
        return importlib.import_module(f"chitragupta.cli.figure.{rest[0]}")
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


def unaccounted(found, split, listed):
    return sorted(set(found) - set(split) - set(listed))


def stale(found, split, listed):
    return sorted(set(listed) - (set(found) - set(split)))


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
