import itertools
import json
import sys

import pytest

from chitragupta.cli import enrich as enrich_cli
from chitragupta.cli.corpus import sync as sync_cli
from chitragupta.cli.draft import book as book_cli
from chitragupta.core import config
from chitragupta.webapp import _jobs
from chitragupta.webapp._routes.jobs import (
    FLAGS,
    AssembleBody,
    EnrichBody,
    SyncBody,
    assemble_options,
    enrich_options,
    sync_options,
)
from tests.conftest import REPO_ROOT

SPECS = REPO_ROOT / "assets" / "schemas"


def _spec_flags(leaf):
    spec = json.loads((SPECS / f"{leaf.replace(' ', '/')}.params.json").read_text("utf-8"))
    return {parameter["dest"]: parameter["flag"] for parameter in spec["parameters"]}


def _sync_bodies():
    for reparse, remove_stale in itertools.product((False, True), repeat=2):
        confirmed = [
            name for name, on in (("reparse", reparse), ("remove_stale", remove_stale)) if on
        ]
        yield SyncBody(reparse=reparse, remove_stale=remove_stale, confirmed=confirmed)


@pytest.mark.parametrize("body", list(_sync_bodies()), ids=repr)
def test_the_sync_command_parses_with_the_clis_own_parser_to_the_body(body, monkeypatch):
    argv = _jobs.command_for("corpus sync", sync_options(body))
    assert argv[:6] == [sys.executable, "-P", "-m", "chitragupta.corpus", "sync", "--json"]
    seen = {}

    def run_lines(build, options, refusals=None):
        seen.update(options)
        return 0

    monkeypatch.setattr(sync_cli, "run_lines", run_lines)
    assert sync_cli.main(argv[5:]) == 0
    assert (seen["reparse"], seen["remove_stale"]) == (body.reparse, body.remove_stale)


def test_every_sync_option_the_cli_has_is_one_the_body_can_send():
    assert _spec_flags("corpus sync") == FLAGS


ENRICH_BODIES = [
    EnrichBody(),
    EnrichBody(stages=["seed-topics"], target="docker"),
    EnrichBody(stages=["docling", "embed"], for_draft="-starts-with-a-dash.md"),
    EnrichBody(for_draft="content/drafts/a b.md"),
]


@pytest.mark.parametrize("body", ENRICH_BODIES, ids=repr)
def test_the_enrich_command_parses_with_the_clis_own_parser_to_the_body(
    body, tmp_path, monkeypatch
):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    argv = _jobs.command_for("enrich", enrich_options(body))
    assert argv[:5] == [sys.executable, "-P", "-m", "chitragupta.enrich", "--json"]
    monkeypatch.setattr(sys, "argv", ["enrich", *argv[4:]])
    parsed = enrich_cli.parse_args()
    assert parsed.json is True and parsed.target == body.target
    assert parsed.stages == (None if body.stages is None else ",".join(body.stages))
    assert parsed.for_draft == body.for_draft


def test_every_enrich_option_the_cli_has_is_one_the_body_can_send():
    assert set(_spec_flags("enrich")) == set(EnrichBody.model_fields)


ASSEMBLE_BODIES = [
    AssembleBody(book="content/drafts/b", confirmed=True),
    AssembleBody(book="content/drafts/b", confirmed=True, author="A. Guest", pdf=False),
    AssembleBody(book="content/drafts/b", confirmed=True, style=True, verbatim=True),
]


@pytest.mark.parametrize("body", ASSEMBLE_BODIES, ids=repr)
def test_the_assemble_command_parses_with_the_clis_own_parser_to_the_body(body):
    options = assemble_options(body)
    argv = _jobs.command_for("draft book assemble", options)
    assert argv[:7] == [
        sys.executable,
        "-P",
        "-m",
        "chitragupta.draft",
        "book",
        "assemble",
        "--json",
    ]
    parsed = book_cli.build_parser().parse_args(argv[5:])
    assert parsed.json is True and parsed.book == body.book
    assert (parsed.author, parsed.pdf, parsed.style, parsed.verbatim) == (
        body.author,
        body.pdf,
        body.style,
        body.verbatim,
    )


def test_every_assemble_option_the_cli_has_is_one_the_body_can_send():
    flags = _spec_flags("draft book assemble")
    assert set(flags) - {"json", "book"} == set(AssembleBody.model_fields) - {"book", "confirmed"}
    assert flags["pdf"] == "--no-pdf"
