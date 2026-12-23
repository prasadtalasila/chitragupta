import inspect
import json
import random
import re
import threading
import time
import types
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.corpus import pdf_split, pdf_text
from chitragupta.core.corpus.pdf_split import _book, _deadline, _dispatch, _join, _mend, _piece

docling_doc = pytest.importorskip("docling_core.types.doc")
pdfium = pytest.importorskip("pypdfium2")

SUCCESS = types.SimpleNamespace(name="SUCCESS")


def _pdf(path: Path, pages: int) -> str:
    pdf = pdfium.PdfDocument.new()
    for _ in range(pages):
        pdf.new_page(200, 200)
    pdf.save(str(path))
    pdf.close()
    return str(path)


def _document(pages: dict[int, list[tuple[str, str]]]):
    document = docling_doc.DoclingDocument(name="piece")
    for number, items in pages.items():
        document.add_page(number, docling_doc.Size(width=200, height=200))
        for label, text in items:
            box = docling_doc.BoundingBox(l=0, t=10, r=10, b=0)
            prov = docling_doc.ProvenanceItem(page_no=number, bbox=box, charspan=(0, len(text)))
            document.add_text(label=docling_doc.DocItemLabel(label), text=text, prov=prov)
    return document


def _texts(document) -> list[str]:
    return [item.text for item in document.texts]


def _book_of(pages: int, limit: float | None = 100.0) -> _book.Book:
    return _book.Book("book", ("job",), "book.pdf", pages, None, limit)


class TestPieceLimit:
    @pytest.mark.parametrize(
        "stall, document, expected",
        [(1800.0, None, 450.0), (1800.0, 600.0, 150.0), (None, 600.0, 150.0), (None, None, None)],
    )
    def test_is_a_quarter_of_the_smaller_timeout(self, monkeypatch, stall, document, expected):
        monkeypatch.setattr(config, "PARSER_STALL_TIMEOUT", stall)
        monkeypatch.setattr(config, "PARSER_DOCUMENT_TIMEOUT", document)
        assert _deadline.piece_limit() == expected


def _spin(seconds: float = 30.0) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        time.sleep(0.001)


class TestWithin:
    def test_no_limit_starts_no_watch(self):
        before = threading.active_count()
        assert _deadline.within(None, threading.active_count) == before

    def test_work_in_time_returns_its_result(self):
        assert _deadline.within(30.0, lambda: "done") == "done"

    def test_an_error_in_the_work_is_its_own(self):
        with pytest.raises(KeyError):
            _deadline.within(30.0, lambda: {}["missing"])

    def test_an_overrun_is_stopped_through_except_exception(self):
        def work():
            try:
                _spin()
            except Exception:  # noqa: BLE001
                pytest.fail("caught as an ordinary exception")

        started = time.monotonic()
        with pytest.raises(_deadline.Overran):
            _deadline.within(0.05, work)
        assert time.monotonic() - started < 10

    def test_is_asked_again_when_the_first_was_swallowed(self, monkeypatch):
        monkeypatch.setattr(_deadline, "_ASK_AGAIN_SECONDS", 0.05)
        swallowed = []

        def work():
            try:
                _spin()
            except _deadline.Overran:
                swallowed.append(True)
            _spin()

        with pytest.raises(_deadline.Overran):
            _deadline.within(0.05, work)
        assert swallowed == [True]

    def test_nothing_arrives_after_it_returned(self):
        for _ in range(30):
            try:
                _deadline.within(0.002, lambda: time.sleep(0.002))
            except _deadline.Overran:
                pass
            _spin(0.005)

    def test_an_overrun_landing_while_stopping_still_ends_the_watch(self, monkeypatch):
        stops = []

        class Watch:
            def __init__(self, seconds):
                self.seconds = seconds

            def start(self):
                pass

            def stop(self):
                stops.append(True)
                if len(stops) == 1:
                    raise _deadline.Overran

        monkeypatch.setattr(_deadline, "_Watch", Watch)
        with pytest.raises(_deadline.Overran):
            _deadline.within(1.0, lambda: "finished just too late")
        assert len(stops) == 2

    def test_a_watch_already_over_asks_nothing(self):
        watch = _deadline._Watch(0.0)
        answers = iter([False, True])
        watch._over = types.SimpleNamespace(wait=lambda _pause: next(answers), is_set=lambda: True)
        watch._wait()


class TestLongPdfs:
    @pytest.fixture(autouse=True)
    def _pooled(self, monkeypatch):
        monkeypatch.setattr(config, "PARSER_WORKERS", 4)

    def test_only_a_pdf_over_forty_pages_is_split(self, tmp_path):
        items = [("at", _pdf(tmp_path / "a.pdf", 40)), ("over", _pdf(tmp_path / "b.pdf", 41))]
        assert pdf_split.long_pdfs(items) == {
            "over": pdf_split.LongPdf(41, _book.fingerprint(items[1][1]))
        }

    def test_one_that_cannot_be_counted_is_left_whole(self, tmp_path):
        broken = tmp_path / "broken.pdf"
        broken.write_text("not a pdf", encoding="utf-8")
        assert pdf_split.long_pdfs([("broken", str(broken)), ("gone", "gone.pdf")]) == {}

    def test_a_book_counts_as_its_starting_pieces(self):
        assert pdf_split.job_count(3, {"book": pdf_split.LongPdf(403, (0, 0))}) == 2 + 41
        assert pdf_split.job_count(3, {}) == 3


class TestBook:
    def test_pieces_are_ten_pages_until_one_lands(self):
        book = _book_of(45)
        assert [book.next_piece() for _ in range(6)] == [
            (1, 10),
            (11, 20),
            (21, 30),
            (31, 40),
            (41, 45),
            None,
        ]

    @pytest.mark.parametrize(
        "seconds, limit, size", [(100, 100, 5), (2000, 100, 2), (1, 100, 20), (450, None, 5)]
    )
    def test_later_pieces_aim_for_half_the_limit(self, seconds, limit, size):
        book = _book_of(400, limit)
        book.timed(book.next_piece(), seconds)
        first, last = book.next_piece()
        assert last - first + 1 == size

    def test_an_overrun_is_halved_and_makes_later_pieces_smaller(self):
        book = _book_of(400)
        first = book.next_piece()
        book.timed(first, 100.0)
        assert book.halve(first)
        assert [book.next_piece() for _ in range(3)] == [(1, 5), (6, 10), (11, 15)]

    def test_a_single_page_cannot_be_halved(self):
        assert not _book_of(41).halve((7, 7))

    def test_a_failed_book_offers_nothing(self):
        book = _book_of(41)
        book.failed = True
        assert book.next_piece() is None

    @pytest.mark.parametrize("seed", range(20))
    def test_every_page_is_parsed_exactly_once(self, seed):
        chance = random.Random(seed)
        book = _book_of(chance.randint(41, 300))
        running, pages = [], []
        while not book.complete:
            while len(running) < 4 and (piece := book.next_piece()):
                running.append(piece)
            piece = running.pop(chance.randrange(len(running)))
            book.timed(piece, chance.uniform(0.1, 200))
            if chance.random() < 0.3 and book.halve(piece):
                continue
            book.landed(piece, Path(f"{piece[0]}.json"))
            pages += range(piece[0], piece[1] + 1)
        assert sorted(pages) == list(range(1, book.pages + 1))
        assert not running and book.next_piece() is None


class TestMend:
    def _mended(self, *pages, cuts=None):
        document = _document(dict(enumerate(pages, 1)))
        _mend.mend(document, cuts or [1])
        return document

    def test_a_paragraph_across_the_cut_is_one_again(self):
        document = self._mended([("text", "The rapid spread of")], [("text", "twins is new.")])
        assert _texts(document) == ["The rapid spread of twins is new."]
        assert [prov.page_no for prov in document.texts[0].prov] == [1, 2]
        assert document.texts[0].prov[1].charspan == (20, 33)

    @pytest.mark.parametrize(
        "before, after",
        [("It ends here.", "Another starts"), ("It goes on", "1. a number"), ("CAPS", "then")],
    )
    def test_docling_s_own_rule_decides(self, before, after):
        document = self._mended([("text", before)], [("text", after)])
        assert _texts(document) == [before, after]

    @pytest.mark.parametrize("between", sorted(_mend._BETWEEN - {"table", "picture"}))
    def test_what_lies_between_is_looked_past(self, between):
        document = self._mended(
            [("text", "carried over"), (between, "the foot")],
            [(between, "the head"), ("text", "to the next")],
        )
        assert "carried over to the next" in _texts(document)

    @pytest.mark.parametrize("label", ["section_header", "list_item", "formula"])
    def test_any_other_item_keeps_them_apart(self, label):
        document = self._mended([("text", "before the")], [(label, "a thing"), ("text", "after")])
        assert _texts(document) == ["before the", "a thing", "after"]

    @pytest.mark.parametrize(
        "before, after, joined",
        [
            ("twin-", "ned systems", "twinned systems"),
            ("twin\u00ad", "ned", "twinned"),
            ("a well-", "Known case", "a well- Known case"),
            ("the x-", "axis", "the x-axis"),
        ],
    )
    def test_a_hyphen_at_the_cut(self, before, after, joined):
        document = self._mended([("text", before)], [("text", after)])
        assert _texts(document) == [joined]
        assert document.texts[0].orig == joined

    def test_a_paragraph_across_three_pieces_is_joined_once(self):
        document = self._mended(
            [("text", "one and")], [("text", "two and")], [("text", "three.")], cuts=[1, 2]
        )
        assert _texts(document) == ["one and two and three."]

    def test_once_across_the_cut_it_takes_in_all_that_runs_on(self):
        document = self._mended(
            [("text", "one and")],
            [("text", "two and"), ("text", "three."), ("text", "Four")],
        )
        assert _texts(document) == ["one and two and three.", "Four"]

    def test_items_of_one_page_are_left_as_docling_left_them(self):
        document = self._mended([("text", "one and"), ("text", "two.")], [("text", "Three")])
        assert _texts(document) == ["one and", "two.", "Three"]

    def test_the_rules_are_still_those_of_the_installed_docling(self):
        order = pytest.importorskip("docling.models.postprocessing.reading_order_rb")
        model = pytest.importorskip("docling.models.stages.reading_order.readingorder_model")
        rule = inspect.getsource(order.ReadingOrderPredictor.predict_merges)
        assert _mend._RUNS_ON.pattern in rule and _mend._CONTINUES.pattern in rule
        skipped = rule.split("skip_labels = [")[1].split("]")[0]
        assert {name.lower() for name in re.findall(r"DocItemLabel\.(\w+)", skipped)} == (
            _mend._BETWEEN
        )
        hyphen = model.ReadingOrderModel._TOKEN_BEFORE_HYPHEN_RE
        assert hyphen.pattern == _mend._TOKEN_BEFORE_HYPHEN.pattern

    def test_a_different_link_is_dropped_as_docling_drops_it(self):
        document = _document({1: [("text", "see the")], 2: [("text", "site")]})
        document.texts[0].hyperlink = Path("somewhere")
        _mend.mend(document, [1])
        assert document.texts[0].hyperlink is None

    def test_an_empty_side_joins_nothing(self):
        assert _texts(self._mended([], [("text", "alone")])) == ["alone"]
        assert _texts(self._mended([("text", "alone and")], [])) == ["alone and"]


def _write(directory: Path, first: int, pages: dict) -> tuple[int, Path]:
    path = directory / f"{first}.json"
    path.write_text(_document(pages).model_dump_json(), encoding="utf-8")
    return first, path


class TestJoin:
    def test_pages_keep_the_pdf_s_own_numbers_whatever_order_they_landed(self, tmp_path):
        files = [
            _write(tmp_path, 3, {3: [("text", "Three.")]}),
            _write(tmp_path, 1, {1: [("text", "One.")], 2: []}),
        ]
        joined = _join.join(files, 3)
        assert [(item.text, item.prov[0].page_no) for item in joined.texts] == [
            ("One.", 1),
            ("Three.", 3),
        ]
        assert sorted(joined.pages) == [1, 2, 3]
        assert joined.name == "piece"

    def test_a_missing_page_is_refused_by_number(self, tmp_path):
        files = [_write(tmp_path, 1, {1: []}), _write(tmp_path, 3, {3: []})]
        with pytest.raises(pdf_text.ExtractionError, match="missing: 2"):
            _join.join(files, 3)

    def test_a_page_held_twice_is_refused(self, tmp_path):
        files = [_write(tmp_path, 1, {1: [], 2: []}), _write(tmp_path, 2, {2: []})]
        with pytest.raises(pdf_text.ExtractionError, match="2 pages once$"):
            _join.join(files, 2)

    def test_a_pdf_replaced_meanwhile_is_refused_and_retried(self, tmp_path):
        pdf = _pdf(tmp_path / "book.pdf", 1)
        joined = pdf_split.Joined([_write(tmp_path, 1, {1: []})], 1, _book.fingerprint(pdf))
        assert pdf_text.check_docling_status(joined.convert(pdf)) is None
        _pdf(tmp_path / "book.pdf", 2)
        with pytest.raises(pdf_text.ExtractionError, match="changed") as caught:
            joined.convert(pdf)
        assert caught.value.transient


class FakeConverter:
    def __init__(self, behave=None):
        self.behave = behave or (lambda first, last: None)
        self.asked = []

    def initialize_pipeline(self, _format):
        pass

    def convert(self, _pdf_path, page_range):
        first, last = page_range
        self.asked.append((first, last))
        self.behave(first, last)
        pages = {n: [("text", f"Page {n}.")] for n in range(first, last + 1)}
        return types.SimpleNamespace(document=_document(pages), status=SUCCESS)


def _piece_job(tmp_path, converter, limit=None, path=None):
    return _piece.PieceJob(
        "book", "b.pdf", (1, 2), path or tmp_path / "1.json", 1, limit, lambda _threads: converter
    )


def _raise(exc):
    raise exc


class TestParsePiece:
    @pytest.fixture(autouse=True)
    def _device(self):
        yield
        pdf_text._reset_worker_device()

    def test_leaves_the_piece_on_disk(self, tmp_path):
        result = _piece.parse_piece(_piece_job(tmp_path, FakeConverter()))
        assert (result.error, result.overran) == (None, False)
        assert sorted(json.loads((tmp_path / "1.json").read_text("utf-8"))["pages"]) == ["1", "2"]

    def test_an_overrun_is_reported_not_raised(self, tmp_path):
        slow = FakeConverter(lambda *_: _spin())
        assert _piece.parse_piece(_piece_job(tmp_path, slow, limit=0.05)).overran

    def test_out_of_gpu_memory_is_retried_on_the_cpu(self, tmp_path):
        def full(*_):
            if pdf_text.worker_device() != "cpu":
                raise RuntimeError("CUDA out of memory")

        converter = FakeConverter(full)
        assert _piece.parse_piece(_piece_job(tmp_path, converter)).error is None
        assert len(converter.asked) == 2

    def test_out_of_memory_on_the_cpu_too_is_retried_next_run(self, tmp_path):
        converter = FakeConverter(lambda *_: _raise(RuntimeError("CUDA out of memory")))
        assert _piece.parse_piece(_piece_job(tmp_path, converter)).error.transient

    def test_a_worker_moved_to_the_cpu_says_so(self, tmp_path):
        assert not _piece.parse_piece(_piece_job(tmp_path, FakeConverter())).demoted
        pdf_text._demote_to_cpu()
        assert _piece.parse_piece(_piece_job(tmp_path, FakeConverter())).demoted

    def test_a_docling_failure_is_this_pdf_s(self, tmp_path):
        converter = FakeConverter(lambda *_: _raise(ValueError("bad xref")))
        error = _piece.parse_piece(_piece_job(tmp_path, converter)).error
        assert isinstance(error, pdf_text.ExtractionError) and str(error) == "bad xref"

    def test_a_missing_docling_keeps_its_type(self, tmp_path):
        converter = FakeConverter(lambda *_: _raise(pdf_text.MissingDependency("no docling")))
        error = _piece.parse_piece(_piece_job(tmp_path, converter)).error
        assert isinstance(error, pdf_text.BackendUnavailable)

    def test_a_piece_that_cannot_be_written_is_retried(self, tmp_path):
        job = _piece_job(tmp_path, FakeConverter(), path=tmp_path / "gone" / "1.json")
        assert _piece.parse_piece(job).error.transient

    def test_anything_else_is_a_document_failure(self, tmp_path):
        class Unwritable(FakeConverter):
            def convert(self, _pdf_path, page_range):
                return types.SimpleNamespace(document=None, status=SUCCESS)

        error = _piece.parse_piece(_piece_job(tmp_path, Unwritable())).error
        assert "unexpected AttributeError" in str(error)


def _finish(work):
    job, joined = work
    return job, [item.text for item in joined.convert(job[1]).document.texts]


class Run:
    def __init__(
        self, tmp_path, books, jobs=(), converter=None, limit=None, executor=None, **order
    ):
        self.said, self.landed, self.tmp_path = [], [], tmp_path
        self.converter = converter or FakeConverter()
        self.order = []
        layer = pdf_split.Layer(
            whole=self._whole,
            finish=_finish,
            converter_for=lambda _threads: self.converter,
            key=lambda job: job[0],
            failed=lambda key, exc: (key, exc),
            say=self.said.append,
        )
        self.executor = executor or ThreadPoolExecutor(1)
        made = []
        for key, pages in books.items():
            pdf = _pdf(tmp_path / f"{key}.pdf", pages)
            long = pdf_split.LongPdf(pages, _book.fingerprint(pdf))
            book = pdf_split.new_book(key, (key, pdf), pdf, 1, long)
            book.limit = limit
            made.append(book)
        self.dispatch = pdf_split.Dispatch(self.executor, 1, list(jobs), made, layer, **order)

    def _whole(self, job):
        self.order.append(job[0])
        if job[-1] == "raises":
            raise ValueError("unpicklable, say")
        return job, "whole"

    def run(self):
        stalled = []
        with self.executor:
            for future in pdf_text.as_they_land(
                self.dispatch.top_up(),
                self.executor,
                stalled,
                self.said.append,
                self.dispatch.top_up,
            ):
                landed = self.dispatch.land(future)
                if landed is not None:
                    self.landed.append(landed)
        self.dispatch.close()
        return self.landed


class TestDispatch:
    def test_a_book_comes_back_whole_and_in_order(self, tmp_path):
        run = Run(tmp_path, {"book": 45})
        ((job, texts),) = run.run()
        assert job[0] == "book"
        assert texts == [f"Page {n}." for n in range(1, 46)]
        assert run.said[0] == "  book: pages 1-10 of 45 parsed in 0s"

    def test_books_go_first_longest_first_then_the_rest(self, tmp_path):
        run = Run(tmp_path, {"short": 41, "long": 60}, jobs=[("paper", "p")])
        assert [job[0] for job, _ in run.run()] == ["long", "short", "paper"]

    def test_books_can_go_last(self, tmp_path):
        run = Run(tmp_path, {"book": 41}, jobs=[("paper", "p")], books_last=True)
        assert [job[0] for job, _ in run.run()] == ["paper", "book"]

    def test_without_a_book_everything_is_submitted_at_once(self, tmp_path):
        run = Run(tmp_path, {}, jobs=[("a", ""), ("b", ""), ("c", "")])
        assert len(run.dispatch.top_up()) == 3
        assert run.dispatch._directory is None
        run.dispatch.close()

    def test_an_overrun_is_halved_and_still_joins(self, tmp_path):
        def slow(first, last):
            if last - first > 6:
                _spin()

        run = Run(tmp_path, {"book": 41}, converter=FakeConverter(slow), limit=0.2)
        ((_job, texts),) = run.run()
        assert texts == [f"Page {n}." for n in range(1, 42)]
        assert (
            "pages 1-10 of 41 ran past the 0s limit for one piece -- trying each half"
            in (run.said[0])
        )

    def test_one_page_over_the_limit_fails_the_book_and_names_it(self, tmp_path):
        def slow(first, last):
            if first <= 7 <= last:
                _spin()

        run = Run(tmp_path, {"book": 41}, converter=FakeConverter(slow), limit=0.2)
        ((key, exc),) = run.run()
        assert key == "book" and exc.timed_out
        assert str(exc).startswith("page 7 of 41: ran past 0s")

    def test_a_failed_piece_fails_only_its_own_book(self, tmp_path):
        def bad(first, last):
            if last == 60:
                error = pdf_text.ExtractionError("bad page")
                error.transient = True
                raise error

        run = Run(tmp_path, {"bad": 60, "good": 41}, converter=FakeConverter(bad))
        first, second = run.run()
        assert first[0] == "bad" and "bad page" in str(first[1])
        assert str(first[1]).startswith("pages ")
        assert second[0][0] == "good" and len(second[1]) == 41

    def test_a_missing_backend_is_passed_on_as_it_is(self, tmp_path):
        missing = pdf_text.MissingDependency("no docling")
        run = Run(tmp_path, {"book": 41}, converter=FakeConverter(lambda *_: _raise(missing)))
        assert run.run() == [("book", missing)]

    def test_a_late_piece_of_a_failed_book_is_ignored(self, tmp_path):
        run = Run(tmp_path, {"book": 41})
        book = run.dispatch._books[0]
        book.failed = True
        late = _piece.PieceResult(1.0, overran=True)
        assert run.dispatch._piece_landed(book, (1, 10), late) is None
        assert run.dispatch._overran
        run.dispatch.close()

    def test_a_whole_document_that_raises_is_its_own_failure(self, tmp_path):
        run = Run(tmp_path, {}, jobs=[("a", "raises"), ("b", "")])
        first, second = run.run()
        assert first[0] == "a" and "unexpected ValueError" in str(first[1])
        assert second == (("b", ""), "whole")

    def test_a_piece_whose_future_raises_fails_the_book(self, tmp_path):
        class Raising:
            def submit(self, *_):
                future = Future()
                future.set_exception(ValueError("cannot pickle"))
                return future

        run = Run(tmp_path, {"book": 41}, executor=Raising())
        (future,) = run.dispatch.top_up()
        key, exc = run.dispatch.land(future)
        assert key == "book" and "cannot pickle" in str(exc)
        run.dispatch.close()

    def test_a_pool_that_dies_leaves_no_result_and_takes_no_more(self, tmp_path):
        class Dying:
            def submit(self, *_):
                future = Future()
                future.set_exception(BrokenProcessPool("killed"))
                return future

        run = Run(tmp_path, {"book": 41}, executor=Dying())
        (future,) = run.dispatch.top_up()
        assert run.dispatch.land(future) is None
        assert isinstance(run.dispatch.broken, BrokenProcessPool)
        assert run.dispatch.top_up() == []
        run.dispatch.close()

    def test_a_pool_already_dead_is_recorded(self, tmp_path):
        class Dead:
            def submit(self, *_):
                raise BrokenProcessPool("already")

        run = Run(tmp_path, {}, jobs=[("a", "")], executor=Dead())
        assert run.dispatch.top_up() == []
        assert isinstance(run.dispatch.broken, BrokenProcessPool)

    def test_nothing_is_left_in_the_temporary_directory(self, tmp_path):
        run = Run(tmp_path, {"book": 41})
        directory = run.dispatch._directory
        assert directory.is_dir()
        run.run()
        assert not directory.exists()

    def test_the_page_overrun_message_names_the_setting(self):
        error = _dispatch._page_overran(450.0, demoted=False)
        assert "[parser].stall_timeout" in str(error) and error.timed_out

    def test_a_page_overrun_without_a_gpu_is_retried_next_run(self):
        error = _dispatch._page_overran(450.0, demoted=True)
        assert error.transient and not getattr(error, "timed_out", False)

    def test_a_worker_without_its_gpu_does_not_set_the_pace(self, tmp_path):
        run = Run(tmp_path, {"book": 60})
        book = run.dispatch._books[0]
        slow = _piece.PieceResult(1000.0, demoted=True)
        run.dispatch._piece_landed(book, book.next_piece(), slow)
        assert book.next_piece() == (11, 20)
        run.dispatch.close()

    @pytest.mark.parametrize("overran", [True, False])
    def test_workers_are_ended_only_after_an_overrun(self, tmp_path, monkeypatch, overran):
        ended = []
        monkeypatch.setattr(pdf_text, "terminate_workers", ended.append)
        run = Run(tmp_path, {"book": 60}, limit=1.0)
        result = _piece.PieceResult(1.0, overran=overran)
        run.dispatch._piece_landed(run.dispatch._books[0], (1, 10), result)
        run.dispatch.close()
        assert ended == [run.executor] * overran
