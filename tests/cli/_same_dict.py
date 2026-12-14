import importlib
import json
import typing

from chitragupta.cli import main as front
from tests.cli._census import verb_module

TERMINAL = frozenset({"result", "refusal", "interrupted", "error"})


def _main(verb):
    module, words = verb_module(verb), verb.split()
    if hasattr(module, "main"):
        return module, module.main, words[2:]
    return module, importlib.import_module(f"chitragupta.cli.{words[0]}").main, words[1:]


def assert_same_dict(verb, argv, capsys, key=None, between=None):
    module, main, mode = _main(verb)
    renders = getattr(module, "RENDERS", {})
    render_text = renders.get(key or verb.split()[-1], getattr(module, "render_text", None))
    text_code = main([*mode, *argv])
    text = capsys.readouterr().out
    if between is not None:
        between()
    json_code = main([*mode, *argv, "--json"])
    document = json.loads(capsys.readouterr().out)
    assert json_code == text_code
    assert render_text(document) == text
    return document


def assert_same_lines(verb, argv, capsys, between=None):
    module = verb_module(verb)
    text_code = front.main([*verb.split(), *argv])
    text = capsys.readouterr().out
    if between is not None:
        between()
    json_code = front.main([*verb.split(), *argv, "--json"])
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert json_code == text_code
    assert (lines[0]["kind"], lines[-1]["kind"]) == ("start", "result")
    for event in lines[1:-1]:
        module.render_event(event)
    rendered = capsys.readouterr().out + module.render_text(lines[-1])
    assert rendered == text
    return lines


def event_kinds(union):
    return {
        kind
        for member in typing.get_args(union)
        for kind in typing.get_args(typing.get_type_hints(member)["kind"])
    }


def assert_stream(lines, terminal, union):
    kinds = [line["kind"] for line in lines]
    assert all(next(iter(line)) == "kind" for line in lines)
    assert kinds[0] == "start"
    assert list(lines[0]) == ["kind", "verb", "command", "version"]
    assert [kind for kind in kinds if kind in TERMINAL] == [terminal]
    assert kinds[-1] == terminal
    assert set(kinds[1:-1]) <= event_kinds(union)
