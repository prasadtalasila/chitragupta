import subprocess
from dataclasses import replace

from chitragupta.core import config_load, report_staging
from chitragupta.core.journal import _steps, _transaction
from chitragupta.core.overlap import doc_index, skipgram
from chitragupta.core.corpus import pdf_text, reranker, sync_pool
from chitragupta.core.corpus.discover import _resolve
from chitragupta.core.draft.style.spelling import check as spelling_check
from chitragupta.core.draft.style import check as style_check, profile as style_profile


def fresh_filing_gate(monkeypatch):
    monkeypatch.setattr(report_staging, "_STATE", report_staging._State())


def toml_settings(monkeypatch, settings):
    monkeypatch.setattr(config_load, "_toml", settings)


def parse_pool(monkeypatch, factory):
    monkeypatch.setattr(pdf_text, "docling_process_pool", lambda workers, _warn: factory(workers))
    monkeypatch.setattr(sync_pool, "ThreadPoolExecutor", lambda max_workers: factory(max_workers))


def discover_models(monkeypatch, *, embedder=None, cross_encoder=None):
    if embedder is not None:
        monkeypatch.setattr(_resolve, "load_embedder", embedder)
    if cross_encoder is not None:
        monkeypatch.setattr(reranker, "load_reranker", lambda _model_id: cross_encoder())


def vale_run(monkeypatch, run):
    monkeypatch.setattr(style_check, "_run", run)
    monkeypatch.setattr(style_profile, "_run", run)
    spelling_run(monkeypatch, _nothing_found)


def spelling_run(monkeypatch, run):
    monkeypatch.setattr(spelling_check, "_run", run)


def _nothing_found(argv, **kwargs):  # pylint: disable=unused-argument
    return subprocess.CompletedProcess(argv, 0, stdout="{}", stderr="")


def look_run(monkeypatch, run):
    from chitragupta.core.figure import _look

    monkeypatch.setattr(_look, "_run", run)


def look_draft_run(monkeypatch, run):
    from chitragupta.core.figure import _look_draft

    monkeypatch.setattr(_look_draft, "_run", run)


def _nothing(*_args):
    pass


def _hooked(before, real, after=_nothing):
    def call(*args):
        before(*args)
        result = real(*args)
        after(*args)
        return result

    return call


# Each hook runs before the journal's own step; raising from it is the fault, and calling again
# with no hook heals the journal.
_PLACE, _PLACED = _steps._place_one, _transaction._placed
_WRITE, _SYNC = _transaction._write_file, _transaction._sync_folder


def before_placing_a_file(monkeypatch, hook=_nothing):
    monkeypatch.setattr(_steps, "_place_one", _hooked(lambda entry, *_: hook(entry), _PLACE))


def before_placing_any(monkeypatch, hook=_nothing):
    monkeypatch.setattr(_transaction, "_placed", _hooked(hook, _PLACED))


def journal_writes(monkeypatch, *, before=_nothing, after=_nothing):
    monkeypatch.setattr(_transaction, "_write_file", _hooked(before, _WRITE, after))


def before_journal_sync(monkeypatch, hook=_nothing):
    monkeypatch.setattr(_transaction, "_sync_folder", _hooked(hook, _SYNC))


def disk_full_placing(monkeypatch, relpath):
    def refuse(entry):
        if entry["path"] == relpath:
            raise OSError("disk full")

    before_placing_a_file(monkeypatch, refuse)


_TIERS = doc_index.TIER, skipgram.TIER


def before_fingerprinting(monkeypatch, hook=_nothing):
    for module, tier in zip((doc_index, skipgram), _TIERS):
        monkeypatch.setattr(module, "TIER", replace(tier, build=_hooked(hook, tier.build)))


def tokenizer_version(monkeypatch, version=doc_index.TIER.tokenizer_version):
    monkeypatch.setattr(doc_index, "TIER", replace(doc_index.TIER, tokenizer_version=version))
