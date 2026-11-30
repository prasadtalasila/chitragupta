import importlib
import sys
import types

import pytest

from chitragupta.cli import corpus, draft, enrich, figure, review, webapp
from chitragupta.cli import main as front
from chitragupta.core import config, events
from chitragupta.core.corpus.enrich import run as enrich_run

NOTE = {"kind": "notice", "channel": "note", "text": "[note] reached the terminal"}


def _emitting(*_args, **_kwargs):
    events.emit(NOTE)
    return 0


def _verb_module():
    return types.SimpleNamespace(main=_emitting, build_parser=lambda parser: parser, run=_emitting)


@pytest.mark.parametrize(
    "command, module",
    [("corpus", "chitragupta.cli.corpus"), ("doctor", "chitragupta.cli.doctor")],
)
def test_the_front_door_prints_what_the_command_it_forwards_to_emits(
    monkeypatch, capsys, command, module
):
    monkeypatch.setitem(sys.modules, module, _verb_module())
    assert front.main([command]) == 0
    assert capsys.readouterr() == ("", "[note] reached the terminal\n")


def test_the_corpus_dispatcher_prints_what_its_verb_emits(monkeypatch, capsys):
    monkeypatch.setitem(sys.modules, "chitragupta.cli.corpus.ledger", _verb_module())
    assert corpus.main(["ledger"]) == 0
    assert capsys.readouterr() == ("", "[note] reached the terminal\n")


def test_the_draft_dispatcher_prints_what_its_verb_emits(monkeypatch, capsys):
    monkeypatch.setitem(draft.VERBS, "references", (_verb_module(), "x"))
    assert draft.main(["references"]) == 0
    assert capsys.readouterr() == ("", "[note] reached the terminal\n")


def test_the_review_dispatcher_prints_what_its_aid_emits(monkeypatch, capsys):
    monkeypatch.setitem(review.AIDS, "provenance", (_verb_module(), "x"))
    assert review.main(["provenance"]) == 0
    assert capsys.readouterr() == ("", "[note] reached the terminal\n")


def test_the_figure_command_prints_what_its_verb_emits(monkeypatch, capsys):
    monkeypatch.setattr(figure, "_check", _emitting)
    assert figure.main(["check", "x.tex"]) == 0
    assert capsys.readouterr() == ("", "[note] reached the terminal\n")


class Stop(Exception):
    pass


def test_the_enrich_command_prints_what_its_run_emits(monkeypatch, capsys):
    def selected(*_args):
        events.emit(NOTE)
        raise Stop

    monkeypatch.setattr(sys, "argv", ["chitragupta enrich"])
    monkeypatch.setattr(enrich_run, "selected_stages", selected)
    with pytest.raises(Stop):
        enrich.main()
    assert capsys.readouterr() == ("", "[note] reached the terminal\n")


def test_the_webapp_command_prints_what_the_server_emits(monkeypatch, capsys):
    def no_project():
        events.emit(NOTE)

    monkeypatch.setattr(config, "discover_project_root", no_project)
    assert webapp.main(["--no-browser", "--port", "8123"]) == 2
    assert capsys.readouterr().err.startswith("[note] reached the terminal\n")


@pytest.mark.parametrize(
    "shim, build, argv, payload",
    [
        ("chitragupta.doctor", "build_doctor", [], {"checks": []}),
        ("chitragupta.init", "build_init", ["unused"], {"report": []}),
        ("chitragupta.install", "build_install", ["os-deps"], {"returncode": 0}),
    ],
)
def test_the_module_form_of_a_package_command_prints_what_its_builder_emits(
    monkeypatch, capsys, shim, build, argv, payload
):
    def built(*_args, **_kwargs):
        events.emit(NOTE)
        return payload

    main = importlib.import_module(shim).main
    monkeypatch.setattr(sys.modules[main.__module__], build, built)
    assert main(argv) == 0
    assert capsys.readouterr().err == "[note] reached the terminal\n"
