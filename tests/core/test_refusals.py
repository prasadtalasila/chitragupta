import json
import sqlite3
import typing
from pathlib import Path

import pytest

from chitragupta.core.draft import snapshots
from chitragupta.core import config_path, refusals, results, runlock
from chitragupta.core.corpus import ledger, ledger_refusals, seed_topics
from chitragupta.core.corpus.discover import _data
from chitragupta.core.draft import dossier, draft_figures, spec, tldr, unit
from chitragupta.core.draft.style.spelling import check as spelling_check
from chitragupta.core.draft.style import (
    check as style_check,
    notes as style_notes,
    profile as style_profile,
)
from chitragupta.core.draft.authorship import _files
from chitragupta.core.draft.dossier import _renames
from chitragupta.core.draft.style import style_md
from chitragupta.core.draft.render_output import _errors
from chitragupta.core.figure import _new
from chitragupta.core import init
from chitragupta.core.review.agenda import _accept
from tests.conftest import run_python

CODES = {
    "chitragupta.core.refusals.Refusal": (1, 422),
    "chitragupta.core.refusals.NotFound": (1, 404),
    "chitragupta.core.refusals.OutsideProject": (1, 403),
    "chitragupta.core.refusals.UsageRefused": (2, 400),
    "chitragupta.core.refusals.Conflict": (1, 409),
    "chitragupta.core.refusals.ToolMissing": (1, 503),
    "chitragupta.core.refusals.WriterBusy": (2, 409),
    "chitragupta.core.refusals.CommandRemoved": (64, 410),
    "chitragupta.core.refusals.WriteScopeRefused": (1, 403),
    "chitragupta.core.refusals.EnvironmentRefused": (1, 422),
    "chitragupta.core.corpus.bib_reader.NoBibFile": (1, 422),
    "chitragupta.core.corpus.ledger_refusals.LedgerUnusable": (1, 422),
    "chitragupta.core.corpus.ledger_refusals.NoLedger": (1, 409),
    "chitragupta.core.corpus.ledger_refusals.StaleLedger": (1, 409),
    "chitragupta.core.corpus.ledger_refusals.UnreadableLedger": (1, 503),
    "chitragupta.core.runlock.AlreadyRunning": (2, 409),
    "chitragupta.core.config_path.OutsideContentDir": (1, 403),
    "chitragupta.core.corpus.ledger.PruneRefused": (1, 409),
    "chitragupta.core.draft.render_output._errors.MissingBinary": (1, 503),
    "chitragupta.core.draft.render_output._errors.ConversionError": (1, 422),
    "chitragupta.core.draft.style.check.MissingBinary": (1, 503),
    "chitragupta.core.draft.style.spelling.check.SpellingUnavailable": (1, 503),
    "chitragupta.core.draft.style.profile.ProfileValeMissing": (1, 503),
    "chitragupta.core.draft.dossier_files.DossierError": (1, 422),
    "chitragupta.core.draft.dossier._renames.RenamesRefused": (1, 422),
    "chitragupta.core.draft.style.style_md.StyleError": (1, 422),
    "chitragupta.core.draft.snapshots.VersionError": (1, 422),
    "chitragupta.core.draft.authorship._files.JournalRefused": (1, 422),
    "chitragupta.core.draft.spec._base.SpecError": (1, 403),
    "chitragupta.core.draft.unit.UnitError": (1, 409),
    "chitragupta.core.draft.tldr.TldrError": (1, 422),
    "chitragupta.core.draft.style.notes.StyleNotesError": (1, 422),
    "chitragupta.core.corpus.seed_topics.SeedTopicsError": (1, 422),
    "chitragupta.core.corpus.citations._gexf.CitationNetworkError": (1, 422),
    "chitragupta.core.init.ScaffoldSourceMissing": (1, 422),
    "chitragupta.core.init.ScaffoldTargetUnsafe": (1, 422),
    "chitragupta.core.install.InstallRefused": (1, 422),
    "chitragupta.core.review.agenda._accept.NotAcceptable": (2, 400),
    "chitragupta.core.review.agenda._accept.RecordUnreadable": (2, 400),
    "chitragupta.core.review.agenda._accept.RecordUnwritable": (1, 500),
    "chitragupta.core.draft.style._preference_store.Unreadable": (1, 409),
    "chitragupta.core.draft.query._store.QueryFromLater": (1, 409),
    "chitragupta.core.draft.query._store.QueryUnreadable": (1, 409),
    "chitragupta.core.figure._new.Refused": (2, 422),
    "chitragupta.core.draft.style.learnt.StyleAbsent": (1, 404),
    "chitragupta.core.figure._commands.FigureUnreadable": (2, 404),
    "chitragupta.core.figure._commands.FigureHomeless": (2, 403),
    "chitragupta.core.figure._commands.FigureToolMissing": (2, 503),
    "chitragupta.core.figure._commands.BrokenInstall": (2, 422),
    "chitragupta.core.figure._commands.LookUnwritable": (2, 422),
    "chitragupta.core.draft.draft_figures.FigureIndexError": (1, 403),
    "chitragupta.core.corpus.discover._data.MissingArtefact": (1, 404),
    "chitragupta.core.corpus.enrich._index_reader.IndexNotBuilt": (1, 404),
    "chitragupta.core.corpus.enrich._scope.ScopeRefused": (3, 422),
    "chitragupta.core.draft.evidence_appendix.PandocFailed": (1, 422),
    "chitragupta.core.draft.retrieve.YPrevRefused": (1, 400),
    "chitragupta.core.draft.render.RenderRefused": (1, 422),
    "chitragupta.core.draft.spec._read.SpecProblems": (1, 409),
    "chitragupta.core.draft.registry.RegistryProblems": (1, 409),
    "chitragupta.core.draft.draft_diff._command.DiffRefused": (1, 422),
    "chitragupta.core.draft.carry.CarryRefused": (1, 422),
    "chitragupta.core.journal._steps.NotWritten": (1, 500),
    "chitragupta.core.review.feedback.rewrite_place.CannotRewrite": (2, 400),
}

REASONS = {
    "chitragupta.core.refusals.Refusal": "refused",
    "chitragupta.core.refusals.EnvironmentRefused": "refused",
    "chitragupta.core.corpus.bib_reader.NoBibFile": "refused",
    "chitragupta.core.corpus.ledger_refusals.LedgerUnusable": "refused",
    "chitragupta.core.refusals.NotFound": "not_found",
    "chitragupta.core.corpus.discover._data.MissingArtefact": "not_found",
    "chitragupta.core.draft.style.learnt.StyleAbsent": "not_found",
    "chitragupta.core.figure._commands.FigureUnreadable": "not_found",
    "chitragupta.core.refusals.OutsideProject": "outside_project",
    "chitragupta.core.config_path.OutsideContentDir": "outside_project",
    "chitragupta.core.draft.spec._base.SpecError": "outside_project",
    "chitragupta.core.draft.draft_figures.FigureIndexError": "outside_project",
    "chitragupta.core.figure._commands.FigureHomeless": "outside_project",
    "chitragupta.core.refusals.UsageRefused": "usage",
    "chitragupta.core.draft.retrieve.YPrevRefused": "usage",
    "chitragupta.core.review.agenda._accept.NotAcceptable": "usage",
    "chitragupta.core.review.feedback.rewrite_place.CannotRewrite": "usage",
    "chitragupta.core.review.agenda._accept.RecordUnreadable": "record_unreadable",
    "chitragupta.core.review.agenda._accept.RecordUnwritable": "not_written",
    "chitragupta.core.draft.query._store.QueryFromLater": "record_unreadable",
    "chitragupta.core.draft.query._store.QueryUnreadable": "record_unreadable",
    "chitragupta.core.refusals.Conflict": "conflict",
    "chitragupta.core.corpus.ledger.PruneRefused": "conflict",
    "chitragupta.core.draft.style._preference_store.Unreadable": "conflict",
    "chitragupta.core.draft.spec._read.SpecProblems": "conflict",
    "chitragupta.core.draft.unit.UnitError": "conflict",
    "chitragupta.core.draft.registry.RegistryProblems": "conflict",
    "chitragupta.core.refusals.ToolMissing": "tool_missing",
    "chitragupta.core.draft.render_output._errors.MissingBinary": "tool_missing",
    "chitragupta.core.draft.style.check.MissingBinary": "tool_missing",
    "chitragupta.core.draft.style.spelling.check.SpellingUnavailable": "tool_missing",
    "chitragupta.core.draft.style.profile.ProfileValeMissing": "tool_missing",
    "chitragupta.core.figure._commands.FigureToolMissing": "tool_missing",
    "chitragupta.core.refusals.WriterBusy": "writer_busy",
    "chitragupta.core.runlock.AlreadyRunning": "writer_busy",
    "chitragupta.core.refusals.CommandRemoved": "command_removed",
    "chitragupta.core.refusals.WriteScopeRefused": "write_scope",
    "chitragupta.core.journal._steps.NotWritten": "not_written",
    "chitragupta.core.corpus.ledger_refusals.NoLedger": "no_ledger",
    "chitragupta.core.corpus.ledger_refusals.StaleLedger": "stale_ledger",
    "chitragupta.core.corpus.ledger_refusals.UnreadableLedger": "unreadable_ledger",
    "chitragupta.core.corpus.seed_topics.SeedTopicsError": "refused",
    "chitragupta.core.corpus.citations._gexf.CitationNetworkError": "refused",
    "chitragupta.core.install.InstallRefused": "refused",
    "chitragupta.core.corpus.enrich._index_reader.IndexNotBuilt": "not_found",
    "chitragupta.core.corpus.enrich._scope.ScopeRefused": "refused",
    "chitragupta.core.draft.dossier_files.DossierError": "refused",
    "chitragupta.core.draft.dossier._renames.RenamesRefused": "refused",
    "chitragupta.core.draft.style.style_md.StyleError": "refused",
    "chitragupta.core.draft.render_output._errors.ConversionError": "refused",
    "chitragupta.core.draft.snapshots.VersionError": "refused",
    "chitragupta.core.draft.authorship._files.JournalRefused": "refused",
    "chitragupta.core.draft.draft_diff._command.DiffRefused": "refused",
    "chitragupta.core.draft.carry.CarryRefused": "refused",
    "chitragupta.core.draft.render.RenderRefused": "refused",
    "chitragupta.core.draft.tldr.TldrError": "refused",
    "chitragupta.core.draft.style.notes.StyleNotesError": "refused",
    "chitragupta.core.draft.evidence_appendix.PandocFailed": "refused",
    "chitragupta.core.figure._new.Refused": "refused",
    "chitragupta.core.figure._commands.BrokenInstall": "refused",
    "chitragupta.core.figure._commands.LookUnwritable": "refused",
    "chitragupta.core.init.ScaffoldSourceMissing": "refused",
    "chitragupta.core.init.ScaffoldTargetUnsafe": "refused",
}

BASES = {
    ledger_refusals.NoLedger: (refusals.Refusal, RuntimeError),
    ledger_refusals.StaleLedger: (ledger_refusals.NoLedger,),
    ledger_refusals.UnreadableLedger: (ledger_refusals.NoLedger,),
    runlock.AlreadyRunning: (refusals.WriterBusy, RuntimeError),
    config_path.OutsideContentDir: (refusals.OutsideProject, RuntimeError),
    ledger.PruneRefused: (refusals.Conflict, RuntimeError),
    _errors.MissingBinary: (refusals.ToolMissing, RuntimeError),
    _errors.ConversionError: (refusals.Refusal, RuntimeError),
    style_check.MissingBinary: (refusals.ToolMissing, RuntimeError),
    spelling_check.SpellingUnavailable: (refusals.ToolMissing, RuntimeError),
    style_profile.ProfileValeMissing: (refusals.ToolMissing, RuntimeError),
    dossier.DossierError: (refusals.Refusal,),
    _renames.RenamesRefused: (dossier.DossierError,),
    style_md.StyleError: (dossier.DossierError,),
    snapshots.VersionError: (refusals.Refusal, ValueError),
    _files.JournalRefused: (refusals.Refusal, ValueError),
    spec.SpecError: (refusals.OutsideProject,),
    unit.UnitError: (refusals.Conflict,),
    tldr.TldrError: (refusals.Refusal,),
    style_notes.StyleNotesError: (refusals.Refusal,),
    seed_topics.SeedTopicsError: (refusals.EnvironmentRefused, RuntimeError),
    init.ScaffoldSourceMissing: (refusals.Refusal,),
    init.ScaffoldTargetUnsafe: (refusals.Refusal,),
    _accept.NotAcceptable: (refusals.UsageRefused, ValueError),
    _new.Refused: (refusals.Refusal, ValueError),
    draft_figures.FigureIndexError: (refusals.OutsideProject, ValueError),
    _data.MissingArtefact: (refusals.NotFound, ValueError),
}

BEFORE = {
    ledger_refusals.NoLedger: RuntimeError,
    ledger_refusals.StaleLedger: ledger_refusals.NoLedger,
    ledger_refusals.UnreadableLedger: ledger_refusals.NoLedger,
    runlock.AlreadyRunning: RuntimeError,
    config_path.OutsideContentDir: RuntimeError,
    ledger.PruneRefused: RuntimeError,
    _errors.MissingBinary: RuntimeError,
    _errors.ConversionError: RuntimeError,
    style_check.MissingBinary: RuntimeError,
    spelling_check.SpellingUnavailable: RuntimeError,
    style_profile.ProfileValeMissing: RuntimeError,
    dossier.DossierError: Exception,
    _renames.RenamesRefused: dossier.DossierError,
    style_md.StyleError: dossier.DossierError,
    snapshots.VersionError: ValueError,
    _files.JournalRefused: ValueError,
    spec.SpecError: Exception,
    unit.UnitError: Exception,
    tldr.TldrError: Exception,
    style_notes.StyleNotesError: Exception,
    seed_topics.SeedTopicsError: RuntimeError,
    init.ScaffoldSourceMissing: Exception,
    init.ScaffoldTargetUnsafe: Exception,
    _accept.NotAcceptable: ValueError,
    _new.Refused: ValueError,
    draft_figures.FigureIndexError: ValueError,
    _data.MissingArtefact: ValueError,
}

_EVERY_REFUSAL = (
    "import importlib, json, pkgutil\n"
    "import chitragupta.core as core\n"
    "from chitragupta.core.refusals import Refusal\n"
    "for found in pkgutil.walk_packages(core.__path__, 'chitragupta.core.'):\n"
    "    importlib.import_module(found.name)\n"
    "def every(cls):\n"
    "    for sub in cls.__subclasses__():\n"
    "        yield sub\n"
    "        yield from every(sub)\n"
    "print(json.dumps({f'{c.__module__}.{c.__qualname__}': [c.exit_code, c.http_status]\n"
    "                  for c in [Refusal, *every(Refusal)]}))\n"
)


def _name(cls):
    return f"{cls.__module__}.{cls.__qualname__}"


def test_every_refusal_under_core_has_the_exit_code_and_http_status_the_table_pins():
    found = json.loads(run_python("-c", _EVERY_REFUSAL, check=True).stdout)
    assert {name: tuple(codes) for name, codes in found.items()} == CODES


def test_every_refusal_under_core_has_the_reason_the_table_pins():
    script = _EVERY_REFUSAL.replace("[c.exit_code, c.http_status]", "c.REASON")
    assert json.loads(run_python("-c", script, check=True).stdout) == REASONS


def test_the_reasons_a_document_may_carry_are_exactly_the_declared_ones():
    assert set(typing.get_args(results.Reason)) == set(REASONS.values())


@pytest.mark.parametrize("cls", list(BASES), ids=_name)
def test_an_existing_exception_keeps_its_base_and_gains_a_refusal(cls):
    assert cls.__bases__ == BASES[cls]
    assert (cls.exit_code, cls.http_status) == CODES[_name(cls)]


def _without_refusals(cls):
    return [c for c in cls.__mro__ if c.__module__ != "chitragupta.core.refusals"]


@pytest.mark.parametrize("cls", list(BEFORE), ids=_name)
def test_every_class_an_except_clause_could_name_before_is_still_in_the_mro_in_order(cls):
    assert _without_refusals(cls) == [cls, *_without_refusals(BEFORE[cls])]


def test_the_exit_code_is_the_class_default_unless_the_raise_site_passes_one():
    plain = refusals.NotFound("no draft at x.md")
    passed = refusals.NotFound("no draft at x.md", exit_code=2)
    assert (plain.exit_code, passed.exit_code, refusals.NotFound.exit_code) == (1, 2, 1)
    assert passed.args == ("no draft at x.md",)
    assert str(passed) == "no draft at x.md"


def test_a_refusal_is_an_exception_and_never_a_verdict():
    assert issubclass(refusals.Refusal, Exception)
    assert refusals.Refusal.__bases__ == (Exception,)


def test_no_ledger_takes_an_exit_code_and_keeps_its_message():
    plain, passed = ledger.NoLedger(), ledger.NoLedger("gone", exit_code=3)
    assert plain.exit_code == 1
    assert str(plain).startswith("No ledger at ")
    assert (str(passed), passed.exit_code) == ("gone", 3)


def test_an_unreadable_ledger_takes_an_exit_code_and_keeps_its_message():
    error = sqlite3.DatabaseError("file is not a database")
    error.sqlite_errorname = "SQLITE_NOTADB"
    path = Path("x/ledger.sqlite")
    plain = ledger.UnreadableLedger(path, error)
    passed = ledger.UnreadableLedger(path, error, exit_code=3)
    assert str(passed) == str(plain)
    assert str(plain).startswith(f"The ledger at {path} exists but could not be read")
    assert (plain.exit_code, passed.exit_code) == (1, 3)


def test_renames_refused_keeps_its_partial_result():
    exc = _renames.RenamesRefused(["a"], {"k": "why"})
    assert (exc.applied, exc.refused, str(exc)) == (["a"], {"k": "why"}, "why")
