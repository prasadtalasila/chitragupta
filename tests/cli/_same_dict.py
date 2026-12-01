import importlib
import json

from tests.cli._census import verb_module


def _main(verb):
    module, words = verb_module(verb), verb.split()
    if hasattr(module, "main"):
        return module, module.main, words[2:]
    return module, importlib.import_module(f"chitragupta.cli.{words[0]}").main, words[1:]


def assert_same_dict(verb, argv, capsys, key=None, between=None):
    module, main, mode = _main(verb)
    renders = getattr(module, "RENDERS", None)
    render_text = renders[key or verb.split()[-1]] if renders else module.render_text
    text_code = main([*mode, *argv])
    text = capsys.readouterr().out
    if between is not None:
        between()
    json_code = main([*mode, *argv, "--json"])
    document = json.loads(capsys.readouterr().out)
    assert json_code == text_code
    assert render_text(document) == text
    return document
