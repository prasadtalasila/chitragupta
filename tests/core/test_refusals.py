import json
import sqlite3
from pathlib import Path

import pytest

from chitragupta.core import config_path, refusals, runlock
from chitragupta.core.corpus import ledger, ledger_refusals, seed_topics
from chitragupta.core.corpus.discover import _data
from chitragupta.core.draft import dossier, draft_figures, spec, style_check, tldr, unit
from chitragupta.core.draft.dossier import _renames, _versions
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
    "chitragupta.core.corpus.ledger_refusals.NoLedger": (1, 409),
    "chitragupta.core.corpus.ledger_refusals.StaleLedger": (1, 409),
    "chitragupta.core.corpus.ledger_refusals.UnreadableLedger": (1, 503),
    "chitragupta.core.runlock.AlreadyRunning": (2, 409),
    "chitragupta.core.config_path.OutsideContentDir": (1, 403),
    "chitragupta.core.corpus.ledger.PruneRefused": (1, 409),
    "chitragupta.core.draft.render_output._errors.MissingBinary": (1, 503),
    "chitragupta.core.draft.render_output._errors.ConversionError": (1, 422),
    "chitragupta.core.draft.style_check.MissingBinary": (1, 503),
    "chitragupta.core.draft.dossier.DossierError": (1, 422),
    "chitragupta.core.draft.dossier._renames.RenamesRefused": (1, 422),
    "chitragupta.core.draft.dossier._versions.VersionError": (1, 422),
    "chitragupta.core.draft.spec.SpecError": (1, 403),
    "chitragupta.core.draft.unit.UnitError": (1, 409),
    "chitragupta.core.draft.tldr.TldrError": (1, 422),
    "chitragupta.core.corpus.seed_topics.SeedTopicsError": (1, 422),
    "chitragupta.core.init.ScaffoldSourceMissing": (1, 422),
    "chitragupta.core.init.ScaffoldTargetUnsafe": (1, 422),
    "chitragupta.core.install.InstallRefused": (1, 422),
    "chitragupta.core.review.agenda._accept.NotAcceptable": (2, 400),
    "chitragupta.core.figure._new.Refused": (2, 422),
    "chitragupta.core.figure._commands.FigureUnreadable": (2, 404),
    "chitragupta.core.figure._commands.FigureHomeless": (2, 403),
    "chitragupta.core.figure._commands.FigureToolMissing": (2, 503),
    "chitragupta.core.figure._commands.BrokenInstall": (2, 422),
    "chitragupta.core.figure._commands.LookUnwritable": (2, 422),
    "chitragupta.core.draft.draft_figures.FigureIndexError": (1, 403),
    "chitragupta.core.corpus.discover._data.MissingArtefact": (1, 404),
    "chitragupta.core.corpus.discover._export.ExportFailed": (1, 422),
    "chitragupta.core.corpus.enrich._scope.ScopeRefused": (3, 422),
    "chitragupta.core.evidence_appendix.PandocFailed": (1, 422),
    "chitragupta.core.draft.retrieve.YPrevRefused": (1, 400),
    "chitragupta.core.draft.render.RenderRefused": (1, 422),
    "chitragupta.core.draft.spec._read.SpecProblems": (1, 409),
    "chitragupta.core.draft.registry.RegistryProblems": (1, 409),
    "chitragupta.core.draft.draft_diff._command.DiffRefused": (1, 422),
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
    dossier.DossierError: (refusals.Refusal,),
    _renames.RenamesRefused: (dossier.DossierError,),
    _versions.VersionError: (refusals.Refusal, ValueError),
    spec.SpecError: (refusals.OutsideProject,),
    unit.UnitError: (refusals.Conflict,),
    tldr.TldrError: (refusals.Refusal,),
    seed_topics.SeedTopicsError: (refusals.Refusal, RuntimeError),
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
    dossier.DossierError: Exception,
    _renames.RenamesRefused: dossier.DossierError,
    _versions.VersionError: ValueError,
    spec.SpecError: Exception,
    unit.UnitError: Exception,
    tldr.TldrError: Exception,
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
