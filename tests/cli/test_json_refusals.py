import functools
import inspect
import io
import json
import sqlite3
import sys
from pathlib import Path

import pytest

from chitragupta.cli import main as front
from chitragupta.core import refusals, results
from tests.cli._census import leaves, verb_module
from tests.cli._refusal import KEYS
from tests.cli.test_json_census import EXCLUDED, JSON_LINES
from tests.conftest import content_draft
from tests.kits.functions import every_subclass

DRAFT = "drafts/t/d.md"
BOOK = "drafts/t/book"

ARGV = {
    "corpus sync": [],
    "enrich": [],
    "corpus ledger": [],
    "corpus topics": [],
    "corpus discover": ["a phrase"],
    "corpus citations": [],
    "corpus pdf": ["k"],
    "draft gate": [DRAFT],
    "draft retrieve search": ["q"],
    "draft retrieve evidence": ["q", "--citekey", "k"],
    "draft references": [DRAFT],
    "draft dossier status": [DRAFT],
    "draft dossier apply-renames": [DRAFT],
    "draft dossier versions": [DRAFT],
    "draft dossier backups": [DRAFT],
    "draft dossier upkeep": [DRAFT],
    "draft dossier sections": [DRAFT],
    "draft dossier outline": [DRAFT],
    "draft dossier brief": [DRAFT, "k"],
    "draft dossier acronyms-suggest": [DRAFT],
    "draft dossier check-evidence": [DRAFT],
    "draft dossier discover": ["a phrase"],
    "draft dossier list": [],
    "draft dossier export": [],
    "draft evidence": [DRAFT],
    "draft render": [DRAFT],
    "draft dossier init": [DRAFT, "--genre", "survey"],
    "draft dossier mark-revision": [DRAFT],
    "draft dossier snapshot": [DRAFT, "--label", "l"],
    "draft dossier stamp": [DRAFT],
    "draft dossier skeleton": [DRAFT],
    "draft dossier declare-author": [DRAFT, "--author", "agents"],
    "draft dossier prune": [DRAFT],
    "draft dossier set-language": [DRAFT, "en-GB"],
    "draft dossier set-card": [DRAFT, "ece-me"],
    "draft dossier style": [DRAFT, "--from", "k"],
    "draft dossier restore": ["a.tar.gz"],
    "draft dossier rollback": [DRAFT, "1"],
    "draft style": [DRAFT],
    "draft style fix": [DRAFT, "3fa9c21"],
    "draft style dismiss": [DRAFT, "3fa9c21.a7b2"],
    "draft style restore": [DRAFT, "3fa9c21.a7b2"],
    "draft spec align": [BOOK],
    "draft spec show": [BOOK],
    "draft spec status": [BOOK],
    "draft unit contract": [BOOK, "u"],
    "draft unit status": [BOOK],
    "draft registry check": [BOOK],
    "draft registry excerpt": [BOOK, "u"],
    "draft registry build": [BOOK],
    "draft registry index": [BOOK, "--idx", "b.idx"],
    "draft spec init": [BOOK],
    "draft spec sign": [BOOK],
    "draft spec seed": [BOOK, "--genre", "survey"],
    "draft spec write": [BOOK],
    "draft unit accept": [BOOK, "u"],
    "draft unit accept-many": [BOOK, "u"],
    "draft book assemble": [BOOK],
    "draft book status": [BOOK],
    "draft tldr show": ["k"],
    "draft figures": ["k"],
    "draft paper": ["k"],
    "draft dossier pick": ["d.md"],
    "draft dossier points": [DRAFT],
    "draft dossier rename-heading": [DRAFT, "--from", "a", "--to", "b"],
    "draft dossier drop-pick": [DRAFT, "--heading", "h", "--citekey", "k", "--digest", "0" * 12],
    "draft dossier stage": [DRAFT, "skeleton"],
    "draft tldr write": ["k"],
    "draft style-notes show": ["k"],
    "draft style-notes write": ["k"],
    "draft diff": [DRAFT],
    "draft tokens mark": [DRAFT],
    "draft tokens show": [],
    "draft carry": [DRAFT, DRAFT],
    "draft query run": ["q"],
    "draft query list": [],
    "draft query show": ["k"],
    "draft query summary": ["k"],
    "draft query delete": ["k"],
    "draft actions list": [],
    "draft actions save": ["x", "--instruction", "y"],
    "draft actions delete": ["x"],
    "draft preferences list": [],
    "draft preferences accept": ["x"],
    "draft preferences decline": ["x"],
    "draft preferences remove": ["x"],
    "draft query send": ["k", "--draft", DRAFT, "--heading", "h"],
    "figure list": [DRAFT],
    "figure check": ["drafts/t/figures/f.tex"],
    "figure new": ["drafts/t/figures", "f", "--layout", "pipeline"],
    "profile card list": [],
    "profile card show": ["x"],
    "profile card check": ["x"],
    "profile card copy": ["x", "y"],
    "profile card delete": ["x"],
    "profile author list": [],
    "profile author show": ["x"],
    "profile author check": ["x"],
    "profile author card": ["x", "--genre", "survey"],
    "profile author copy": ["x", "y"],
    "profile author delete": ["x"],
    "profile technique list": [],
    "profile technique show": ["x"],
    "doctor": [],
    "config list": [],
    "config get": ["parser.ocr"],
    "config set": ["parser.ocr", "true", "--yes"],
    "config wizard": [],
    "figure sync": [],
    "figure look": ["drafts/t/figures/f.tex"],
    "review provenance": [DRAFT],
    "review verbatim scan": [DRAFT],
    "review verbatim recheck": [DRAFT, "--baseline", "b.json"],
    "review verbatim overlap": [DRAFT, "k"],
    "review verbatim locate": ["k", "a phrase"],
    "review coverage": [DRAFT, "--query", "q"],
    "review synthesis": [DRAFT],
    "review figure": [DRAFT],
    "review uncited": [DRAFT],
    "review quotation": [DRAFT],
    "review agenda": [DRAFT],
    "review support": [DRAFT],
    "review union": [DRAFT],
    "review digest": [DRAFT],
    "review authorship": [DRAFT],
    "review reader": [DRAFT],
    "review activity": [],
    "review results": [DRAFT],
    "review sources": [DRAFT],
    "review candidates": [DRAFT],
    "review uncited-cards": [DRAFT],
    "review verbatim-cards": [DRAFT],
    "review feedback": [DRAFT],
}

SPECIAL = {
    "SpecProblems": lambda cls: cls(["planted"], Path("spec.toml")),
    "RegistryProblems": lambda cls: cls([("u", "planted")], "planted"),
    "UnreadableLedger": lambda cls: cls(Path("l.sqlite"), sqlite3.DatabaseError("planted")),
    "RenamesRefused": lambda cls: cls([], {"k": "planted"}),
}


def _planted():
    every = [refusals.Refusal, *every_subclass(refusals.Refusal)]
    unraised = [cls for cls in every if cls.__module__.startswith("chitragupta.webapp.")]
    classes = [cls for cls in every if cls not in (refusals.WriteScopeRefused, *unraised)]
    return [SPECIAL.get(cls.__name__, lambda c: c("planted"))(cls) for cls in classes]


def _with_json():
    return sorted(p for p in leaves() if p not in EXCLUDED)


def test_every_verb_with_json_is_planted_with_a_refusal():
    assert sorted(ARGV) == _with_json()


def _plant(monkeypatch, verb, exc):
    monkeypatch.setattr(results, "REGISTRY", {k: list(v) for k, v in results.REGISTRY.items()})
    for original in list(results.REGISTRY[verb]):

        def raising(*_args, **_kwargs):
            raise exc

        raising.__signature__ = inspect.signature(original.__wrapped__)
        planted = results.command(results.INVOCATIONS[verb])(raising)
        for module in list(sys.modules.values()):
            if getattr(module, "__name__", "").startswith("chitragupta.cli"):
                for name, value in list(vars(module).items()):
                    if value is original:
                        monkeypatch.setattr(module, name, planted)


# Building a group's parser is most of the time of a call, and it holds nothing a planted refusal changes.
@pytest.fixture(autouse=True, scope="module")
def _each_parser_built_once():
    with pytest.MonkeyPatch.context() as patch:
        for name, module in list(sys.modules.items()):
            build = getattr(module, "build_parser", None)
            if (
                name.startswith("chitragupta.cli")
                and build
                and not inspect.signature(build).parameters
            ):
                patch.setattr(module, "build_parser", functools.cache(build))
        yield


def _run(argv, capsys):
    try:
        code = front.main(argv)
    except refusals.Refusal as raised:
        code = type(raised)
    out, err = capsys.readouterr()
    return code, out, err


def _lines(exc, text, json_out, json_err):
    text_code, text_out, text_err = text
    start, terminal = [json.loads(line) for line in json_out.splitlines()]
    assert list(start) == ["kind", "verb", "command", "version"]
    if isinstance(text_code, type):
        assert text_out == ""
        assert terminal == {"kind": "error", "message": f"{type(exc).__name__}: {exc}"}
        return 0
    assert list(terminal) == ["kind", *KEYS]
    assert terminal["refusal"] == {
        "reason": exc.REASON,
        "message": str(exc),
        "exit_code": text_code,
    }
    assert terminal == {"kind": "refusal", **{key: start[key] for key in KEYS[:3]}} | {
        "refusal": terminal["refusal"],
        "notes": [],
    }
    assert json_err == text_out + text_err
    return 1


@pytest.fixture
def project(isolated_config, monkeypatch):
    monkeypatch.chdir(isolated_config.CONTENT_DIR.parent)
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    for name in (DRAFT, f"{BOOK}/book.md"):
        content_draft(isolated_config, name).write_text("Text.\n", encoding="utf-8")
    return isolated_config


@pytest.mark.parametrize("verb", sorted(ARGV))
def test_a_refusal_under_json_is_one_document_or_leaves_as_in_text_mode(verb, project, capsys):
    path = ["content/" + a if a.startswith("drafts/") else a for a in ARGV[verb]]
    argv = [*verb.split(), *path]
    verb_module(verb)
    printed = 0
    for exc in _planted():
        with pytest.MonkeyPatch.context() as patch:
            _plant(patch, verb, exc)
            text_code, text_out, text_err = _run(argv, capsys)
            json_code, json_out, json_err = _run([*argv, "--json"], capsys)
        assert json_code == text_code, (verb, type(exc))
        if verb in JSON_LINES:
            printed += _lines(exc, (text_code, text_out, text_err), json_out, json_err)
            continue
        if isinstance(text_code, type):
            assert json_out == "" == text_out, (verb, type(exc))
            continue
        printed += 1
        document = json.loads(json_out)
        assert list(document) == KEYS
        assert (document["verb"], document["notes"]) == (verb, [])
        assert document["command"].startswith(f"python -m chitragupta.{verb.split()[0]} ")
        assert document["refusal"] == {
            "reason": exc.REASON,
            "message": str(exc),
            "exit_code": text_code,
        }
        assert json_out == json.dumps(document, indent=2) + "\n"
        assert json_err == text_out + text_err
    assert printed


@pytest.mark.parametrize("verb", sorted(ARGV))
def test_every_verb_prints_the_scope_guards_refusal_in_both_modes(verb, project, capsys):
    path = ["content/" + a if a.startswith("drafts/") else a for a in ARGV[verb]]
    argv = [*verb.split(), *path]
    verb_module(verb)
    exc = refusals.WriteScopeRefused("planted")
    with pytest.MonkeyPatch.context() as patch:
        _plant(patch, verb, exc)
        text_code, text_out, text_err = _run(argv, capsys)
        json_code, json_out, json_err = _run([*argv, "--json"], capsys)
    assert text_code == json_code == 1
    assert "planted" in text_out + text_err
    last = json.loads(json_out.splitlines()[-1] if verb in JSON_LINES else json_out)
    assert last["refusal"]["reason"] == "write_scope"
