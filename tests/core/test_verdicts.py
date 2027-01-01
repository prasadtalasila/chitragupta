import importlib
import sys

from chitragupta.core import verdicts


def failed_count(payload):
    return 1 if payload["failed"] else 0


def test_the_table_holds_a_row_for_each_split_command_with_a_verdict():
    assert verdicts.VERDICTS == {
        "corpus discover": "chitragupta.core.corpus.discover:discover_verdict",
        "corpus ledger": "chitragupta.core.corpus.ledger_view:ledger_verdict",
        "corpus sync": "chitragupta.core.corpus.sync:sync_verdict",
        "corpus topics": "chitragupta.core.corpus.seed_topics:topics_verdict",
        "draft carry": "chitragupta.core.draft.carry.command:carry_verdict",
        "draft dossier apply-renames": (
            "chitragupta.core.draft.dossier._renames:dossier_apply_renames_verdict"
        ),
        "draft dossier brief": "chitragupta.core.draft.dossier._brief:dossier_brief_verdict",
        "draft dossier outline": "chitragupta.core.draft.dossier._outline:dossier_outline_verdict",
        "draft dossier prune": "chitragupta.core.draft.dossier._prune:dossier_prune_verdict",
        "draft dossier stage": "chitragupta.core.draft.dossier._stage_command:dossier_stage_verdict",
        "draft dossier status": "chitragupta.core.draft.dossier._status:dossier_status_verdict",
        "draft dossier style": "chitragupta.core.draft.style.learnt:dossier_style_verdict",
        "draft gate": "chitragupta.core.draft.citation_gate:gate_verdict",
        "draft book assemble": "chitragupta.core.draft.book._run:book_assemble_verdict",
        "draft registry build": "chitragupta.core.draft.registry._commands:registry_build_verdict",
        "draft spec align": "chitragupta.core.draft.spec._align:spec_align_verdict",
        "draft spec status": "chitragupta.core.draft.spec._commands:spec_status_verdict",
        "draft unit accept-many": (
            "chitragupta.core.draft.unit._accept_many:unit_accept_many_verdict"
        ),
        "draft unit status": "chitragupta.core.draft.unit._commands:unit_status_verdict",
        "enrich": "chitragupta.core.corpus.enrich.run:enrich_verdict",
        "install": "chitragupta.core.install:install_verdict",
        "figure sync": "chitragupta.core.figure._commands:figure_sync_verdict",
        "profile author check": "chitragupta.core.profile.cards:card_check_verdict",
        "profile card check": "chitragupta.core.profile.cards:card_check_verdict",
    }


def test_a_command_without_a_row_exits_0():
    assert verdicts.exit_code("draft references", {"failed": 3}) == 0


def test_a_row_names_the_function_that_reads_the_payload(monkeypatch):
    monkeypatch.setitem(verdicts.VERDICTS, "corpus ledger", f"{__name__}:failed_count")
    assert verdicts.exit_code("corpus ledger", {"failed": 2}) == 1
    assert verdicts.exit_code("corpus ledger", {"failed": 0}) == 0


def test_a_rows_module_is_imported_only_when_its_verb_exits(monkeypatch):
    name = "chitragupta.core.overlap.porter_stemmer"
    monkeypatch.delitem(sys.modules, name, raising=False)
    monkeypatch.setitem(verdicts.VERDICTS, "draft style", f"{name}:stem")
    monkeypatch.setitem(verdicts.VERDICTS, "corpus ledger", f"{__name__}:failed_count")
    verdicts.exit_code("corpus ledger", {"failed": 0})
    assert name not in sys.modules


def test_every_row_names_a_function_that_exists():
    for verb, row in verdicts.VERDICTS.items():
        module, _, function = row.partition(":")
        assert callable(getattr(importlib.import_module(module), function)), verb
