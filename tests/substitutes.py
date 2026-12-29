from chitragupta.core import (
    _journal,
    _journal_steps,
    config_load,
    overlap_index_corpus,
    overlap_index_doc,
    overlap_skipgram,
)
from chitragupta.core.corpus import pdf_text, reranker, sync_pool
from chitragupta.core.corpus.discover import _resolve
from chitragupta.core.draft import style_check, style_profile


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
_PLACE, _PLACED = _journal_steps._place_one, _journal._placed
_WRITE, _SYNC = _journal._write_file, _journal._sync_folder


def before_placing_a_file(monkeypatch, hook=_nothing):
    monkeypatch.setattr(
        _journal_steps, "_place_one", _hooked(lambda entry, *_: hook(entry), _PLACE)
    )


def before_placing_any(monkeypatch, hook=_nothing):
    monkeypatch.setattr(_journal, "_placed", _hooked(hook, _PLACED))


def journal_writes(monkeypatch, *, before=_nothing, after=_nothing):
    monkeypatch.setattr(_journal, "_write_file", _hooked(before, _WRITE, after))


def before_journal_sync(monkeypatch, hook=_nothing):
    monkeypatch.setattr(_journal, "_sync_folder", _hooked(hook, _SYNC))


def disk_full_placing(monkeypatch, relpath):
    def refuse(entry):
        if entry["path"] == relpath:
            raise OSError("disk full")

    before_placing_a_file(monkeypatch, refuse)


_BUILDS = overlap_index_doc._build_fingerprint, overlap_skipgram._build_fingerprint
_TOKENIZER = overlap_index_doc._TOKENIZER_VERSION


def before_fingerprinting(monkeypatch, hook=_nothing):
    grams, skipgrams = _BUILDS
    monkeypatch.setattr(overlap_index_doc, "_build_fingerprint", _hooked(hook, grams))
    monkeypatch.setattr(overlap_skipgram, "_build_fingerprint", _hooked(hook, skipgrams))


def tokenizer_version(monkeypatch, version=_TOKENIZER):
    monkeypatch.setattr(overlap_index_doc, "_TOKENIZER_VERSION", version)
    monkeypatch.setattr(overlap_index_corpus, "_DOC_TOKENIZER_VERSION", version)
