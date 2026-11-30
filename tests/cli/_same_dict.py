import json

from tests.cli._census import verb_module


def assert_same_dict(verb, argv, capsys, key=None):
    module = verb_module(verb)
    mode = verb.split()[2:]
    renders = getattr(module, "RENDERS", None)
    render_text = renders[key or verb.split()[-1]] if renders else module.render_text
    text_code = module.main([*mode, *argv])
    text = capsys.readouterr().out
    json_code = module.main([*mode, *argv, "--json"])
    document = json.loads(capsys.readouterr().out)
    assert json_code == text_code
    assert render_text(document) == text
    return document
