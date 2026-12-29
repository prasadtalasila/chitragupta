import pickle
import types
from concurrent.futures import Future
from concurrent.futures.process import BrokenProcessPool

import pytest

from chitragupta.core import config
from chitragupta.core.corpus import pdf_split, pdf_text, sync_pool
from chitragupta.core.corpus.enrich import _docling_pool, docling_parse
from chitragupta.core.corpus.enrich.corpus import CorpusDoc
from chitragupta.core.corpus.pdf_split import _book, _join, _piece
from chitragupta.core.corpus import passages

from tests.core.corpus.test_pdf_split import FakeConverter, _pdf, _raise

PAGES = 45


def _long(pdf_path: str) -> dict:
    return {"book": pdf_split.LongPdf(PAGES, _book.fingerprint(pdf_path))}


@pytest.fixture(autouse=True)
def _pooled(isolated_config, monkeypatch, thread_executor):
    monkeypatch.setattr(config, "PARSER", "docling")
    monkeypatch.setattr(config, "PARSER_WORKERS", 4)
    monkeypatch.setattr(config, "DOCLING_IMAGES", False)
    monkeypatch.setattr(pdf_text._sizing, "allowed_cpus", lambda: 48)
    monkeypatch.setattr(sync_pool, "_executor_for", thread_executor)
    monkeypatch.setattr(_docling_pool, "_executor_for", thread_executor)


def _converting(monkeypatch, behave=None) -> FakeConverter:
    converter = FakeConverter(behave)
    monkeypatch.setattr(pdf_text, "_docling_converter", lambda _threads: converter)
    monkeypatch.setattr(_docling_pool, "_worker_converter", lambda _threads: converter)
    return converter


class _DyingPool:
    def __init__(self, pieces: int):
        self.pieces = pieces

    def submit(self, work, argument):
        future = Future()
        if self.pieces == 0:
            future.set_exception(BrokenProcessPool("a worker died"))
        else:
            self.pieces -= 1
            future.set_result(work(argument))
        return future

    def shutdown(self, *_args, **_kwargs):
        pass


class TestSync:
    @pytest.fixture
    def ref(self, tmp_path):
        pdf = _pdf(tmp_path / "book.pdf", PAGES)
        return types.SimpleNamespace(citekey="book", pdf_path=pdf)

    def _parse(self, ref, long=None):
        landed = []
        results = sync_pool._parse_parallel(
            [ref], 4, 1, lambda *result: landed.append(result), long or _long(ref.pdf_path)
        )
        assert list(results) == landed
        return landed[0]

    def test_a_split_book_writes_what_a_whole_parse_writes(self, ref, monkeypatch):
        converter = _converting(monkeypatch)
        _key, out_path, exc = self._parse(ref)
        assert exc is None and len(converter.asked) == 5
        text = (config.PARSED_DIR / "book.txt").read_text(encoding="utf-8")
        assert out_path == str(config.PARSED_DIR / "book.txt")
        assert [page.strip() for page in text.split("\f")] == [
            f"Page {n}." for n in range(1, PAGES + 1)
        ]
        records = passages.read_records(passages.sidecar_path("book"))
        assert [record["page"] for record in records] == list(range(1, PAGES + 1))

    def test_a_failed_book_keeps_no_old_sidecar(self, ref, monkeypatch):
        config.PARSED_DIR.mkdir(parents=True)
        passages.write_sidecar("book", [{"text": "stale", "label": "text", "page": 1}])
        _converting(monkeypatch, lambda *_: _raise(ValueError("bad")))
        _key, out_path, exc = self._parse(ref)
        assert out_path is None and str(exc).startswith("pages ")
        assert passages.read_records(passages.sidecar_path("book")) is None

    def test_a_sidecar_that_cannot_be_cleared_is_reported_by_the_whole_parse(
        self, ref, monkeypatch
    ):
        def refuse(_citekey):
            raise PermissionError("read-only")

        seen = []

        def extract_one(job):
            seen.append(job)
            return job[1], None, pdf_text.ExtractionError("read-only")

        monkeypatch.setattr(passages, "clear_sidecar", refuse)
        monkeypatch.setattr(pdf_text, "extract_one", extract_one)
        assert str(self._parse(ref)[2]) == "read-only"
        assert seen == [(ref.pdf_path, "book", 1)]

    def test_a_pdf_that_grew_after_it_was_counted_is_refused(self, ref, monkeypatch):
        _converting(monkeypatch)
        long = _long(ref.pdf_path)
        _pdf(tmp := ref.pdf_path, PAGES + 1)
        _key, out_path, exc = self._parse(ref, long)
        assert out_path is None and exc.transient and "changed" in str(exc)
        assert _book.fingerprint(tmp) != long["book"].stamp

    def test_a_pool_that_dies_mid_book_leaves_it_for_the_next_run(self, ref, monkeypatch):
        _converting(monkeypatch)
        monkeypatch.setattr(sync_pool, "_executor_for", lambda _workers: _DyingPool(2))
        _key, out_path, exc = self._parse(ref)
        assert out_path is None and exc.transient
        assert not (config.PARSED_DIR / "book.txt").exists()

    def test_one_book_alone_gets_a_worker_for_each_piece(self, ref):
        long = pdf_split.long_pdfs([(ref.citekey, ref.pdf_path)])
        assert long == _long(ref.pdf_path)
        assert pdf_text.resolve_workers(pdf_split.job_count(1, long), docling=True)[0] == 4

    def test_a_serial_run_splits_nothing(self, ref, monkeypatch):
        monkeypatch.setattr(config, "PARSER_WORKERS", 1)
        assert pdf_split.long_pdfs([(ref.citekey, ref.pdf_path)]) == {}


class TestEnrich:
    @pytest.fixture
    def doc(self, tmp_path):
        pdf = _pdf(tmp_path / "book.pdf", PAGES)
        return CorpusDoc(citekey="book", title="t", pdf_path=pdf)

    @pytest.fixture
    def paper(self, tmp_path):
        return CorpusDoc(citekey="paper", title="t", pdf_path=_pdf(tmp_path / "paper.pdf", 2))

    def _whole_papers(self, monkeypatch):
        real = _docling_pool.parse_one

        def parse_one(job, converter=None):
            if converter is None:
                return job[0].citekey, "ok: whole", {}
            return real(job, converter)

        monkeypatch.setattr(_docling_pool, "parse_one", parse_one)

    def test_a_split_book_is_written_and_cached(self, doc, paper, monkeypatch):
        _converting(monkeypatch)
        self._whole_papers(monkeypatch)
        status = docling_parse.parse_corpus([doc, paper])
        assert status["paper"] == "ok: whole"
        assert status["book"].startswith("ok:")
        text = (config.DOCLING_DIR / "book.md").read_text(encoding="utf-8")
        assert text.split("\n\n") == [f"Page {n}." for n in range(1, PAGES + 1)]
        assert docling_parse._is_cached(doc, docling_parse._load_cache())

    def test_a_failed_piece_is_the_book_s_error(self, doc, monkeypatch):
        _converting(monkeypatch, lambda *_: _raise(ValueError("bad")))
        status = docling_parse.parse_corpus([doc])
        assert status["book"].startswith("error: pages ")
        assert not (config.DOCLING_DIR / "book.md").exists()

    def test_a_pool_that_dies_mid_book_starts_it_again(self, doc, monkeypatch):
        _converting(monkeypatch)
        pools = [_DyingPool(2), _DyingPool(-1)]
        monkeypatch.setattr(_docling_pool, "_executor_for", lambda _workers: pools.pop(0))
        assert docling_parse.parse_corpus([doc])["book"].startswith("ok:")

    def test_one_worker_parses_it_whole(self, doc):
        assert _docling_pool._books([(doc, 1)], 1, _long(doc.pdf_path)) == ([], [(doc, 1)])

    def test_a_book_whose_pieces_kill_the_pool_goes_last_then_whole(self, doc, paper, monkeypatch):
        self._whole_papers(monkeypatch)

        class DiesOnABook:
            def submit(self, work, argument):
                future = Future()
                if work is _piece.parse_piece:
                    future.set_exception(BrokenProcessPool("a worker died"))
                else:
                    future.set_result(work(argument))
                return future

            def shutdown(self, *_args, **_kwargs):
                pass

        monkeypatch.setattr(_docling_pool, "_executor_for", lambda _workers: DiesOnABook())
        status = docling_parse.parse_corpus([doc, paper])
        assert status == {"paper": "ok: whole", "book": "ok: whole"}


@pytest.mark.parametrize("pool", [sync_pool, _docling_pool])
def test_all_that_crosses_to_a_worker_pickles(pool, tmp_path):
    layer = pool._layer()
    job = _piece.PieceJob("k", "k.pdf", (1, 2), tmp_path, 1, 450.0, layer.converter_for)
    joined = _join.Joined([(1, tmp_path)], 2, (0, 0))
    sent = (job, joined, layer.whole, layer.finish, _piece.parse_piece)
    assert pickle.loads(pickle.dumps(sent)) == sent
