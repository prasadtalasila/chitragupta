from types import SimpleNamespace

import pytest

from chitragupta.core.draft.book import _pdf
from chitragupta.core.draft.book._context import Stop
from chitragupta.core.draft.registry import RegistryProblems
from tests.core.draft import book_kit

BOOK_SPEC = book_kit.OUTLINE
GOOD_LOG = "Output written on book.pdf (12 pages, 4000 bytes).\n"


class Toolchain:
    def __init__(self, monkeypatch, *, log=GOOD_LOG, blg="Done.\n"):
        self.calls, self.log, self.blg = [], log, blg
        self.launches = []
        self.codes = {}
        monkeypatch.setattr(_pdf.programs, "resolve_program", lambda name: f"/bin/{name}")
        monkeypatch.setattr(_pdf.programs, "require_program", lambda name: name)
        monkeypatch.setattr(_pdf, "_run", self)

    def __call__(self, argv, cwd, **options):
        name = argv[0]
        self.calls.append(name)
        self.launches.append((argv, options.get("env")))
        if name == "lualatex":
            (cwd / "book.log").write_text(self.log, encoding="utf-8")
            (cwd / "book.pdf").write_bytes(b"%PDF-1.5")
        elif self.blg is not None:
            (cwd / "book.blg").write_text(self.blg, encoding="utf-8")
        return SimpleNamespace(returncode=self.codes.get(len(self.calls), 0))


@pytest.fixture
def ctx(signed_book):
    ctx = book_kit.context(signed_book)
    ctx.cites = True
    return ctx


def test_a_book_built_with_no_pdf_says_it_was_not_selected(ctx):
    ctx.pdf = False
    outcome = _pdf.build(ctx)
    assert (outcome.state, outcome.summary) == ("skipped", "not selected (--no-pdf)")


def test_missing_tex_tools_skip_the_pdf_by_name_and_name_the_remedy(ctx, monkeypatch):
    monkeypatch.setattr(
        _pdf.programs, "resolve_program", lambda name: None if name == "bibtexu" else name
    )
    outcome = _pdf.build(ctx)
    assert outcome.state == "skipped"
    assert outcome.summary.startswith("bibtexu not found, so no PDF; book.tex is built.")
    assert "chitragupta install os-deps" in outcome.summary
    assert ctx.status.doc["pdf"] is None


def test_both_missing_are_named_together(ctx, monkeypatch):
    monkeypatch.setattr(_pdf.programs, "resolve_program", lambda name: None)
    assert _pdf.build(ctx).summary.startswith("lualatex and bibtexu not found")


def test_the_four_passes_run_in_order_and_the_page_count_is_recorded(ctx, monkeypatch):
    toolchain = Toolchain(monkeypatch)
    outcome = _pdf.build(ctx)
    assert toolchain.calls == ["lualatex", "bibtexu", "lualatex", "lualatex"]
    assert (outcome.state, outcome.summary, outcome.lines) == ("ok", "12 pages", [])
    assert ctx.status.doc["pdf"] == {"path": "book.pdf", "pages": 12}


def test_a_book_that_cites_nothing_is_built_without_bibtexu(ctx, monkeypatch):
    toolchain = Toolchain(monkeypatch, blg="(There was 1 error message)\n")
    ctx.cites = False
    assert _pdf.build(ctx).state == "ok"
    assert toolchain.calls == ["lualatex", "lualatex", "lualatex"]


def test_a_log_with_no_page_count_still_records_the_pdf(ctx, monkeypatch):
    Toolchain(monkeypatch, log="")
    outcome = _pdf.build(ctx)
    assert outcome.summary == "built" and ctx.status.doc["pdf"]["pages"] is None


def test_an_index_adds_the_index_step_and_one_more_pass(ctx, monkeypatch):
    toolchain = Toolchain(monkeypatch)
    ctx.index_terms = True
    seen = {}
    monkeypatch.setattr(
        _pdf,
        "build_registry_index",
        lambda book, idx: seen.update(idx=idx) or {"entries": 118},
    )
    outcome = _pdf.build(ctx)
    assert toolchain.calls == ["lualatex", "bibtexu", "lualatex", "lualatex", "lualatex"]
    assert outcome.summary == "12 pages, index built: 118 entries"
    assert seen["idx"].endswith("book.idx")


def test_an_index_that_cannot_be_built_stops_and_leaves_no_pdf(ctx, monkeypatch):
    Toolchain(monkeypatch)
    ctx.index_terms = True

    def refuse(book, idx):
        raise RegistryProblems(
            [("index", "a chapter was rendered against an older term table")], "x"
        )

    monkeypatch.setattr(_pdf, "build_registry_index", refuse)
    with pytest.raises(Stop) as stopped:
        _pdf.build(ctx)
    assert stopped.value.stage == "chapters"
    assert stopped.value.lines == ["[index] a chapter was rendered against an older term table"]
    assert not (ctx.folder / "book.pdf").exists()


def test_lualatex_failing_shows_the_first_error_and_removes_the_partial_pdf(ctx, monkeypatch):
    log = "x\n! Undefined control sequence.\nl.1 \\foo\n    bar\nmore\nnever shown\n"
    toolchain = Toolchain(monkeypatch, log=log)
    toolchain.codes[1] = 1
    with pytest.raises(Stop) as stopped:
        _pdf.build(ctx)
    assert str(stopped.value) == "lualatex stopped (book.log has the whole error)."
    assert stopped.value.lines == ["! Undefined control sequence.", "l.1 \\foo", "    bar", "more"]
    assert not (ctx.folder / "book.pdf").exists() and toolchain.calls == ["lualatex"]


def test_lualatex_failing_with_no_error_line_shows_the_end_of_the_log(ctx, monkeypatch):
    toolchain = Toolchain(monkeypatch, log="a\nb\nc\nd\ne\n")
    toolchain.codes[1] = 1
    with pytest.raises(Stop) as stopped:
        _pdf.build(ctx)
    assert stopped.value.lines == ["b", "c", "d", "e"]


def test_bibtexu_reporting_errors_stops_even_though_lualatex_would_exit_0(ctx, monkeypatch):
    Toolchain(monkeypatch, blg="I couldn't open\n(There were 2 error messages)\n")
    with pytest.raises(Stop) as stopped:
        _pdf.build(ctx)
    assert str(stopped.value) == "bibtexu failed: There were 2 error messages."


def test_bibtexu_writing_nothing_stops(ctx, monkeypatch):
    Toolchain(monkeypatch, blg=None)
    with pytest.raises(Stop) as stopped:
        _pdf.build(ctx)
    assert str(stopped.value) == "bibtexu failed: it wrote no book.blg."


def test_bibtexu_exiting_1_on_warnings_alone_is_not_a_failure(ctx, monkeypatch):
    toolchain = Toolchain(monkeypatch, blg="Warning--empty booktitle\n")
    toolchain.codes[2] = 1
    assert _pdf.build(ctx).state == "ok"


def test_a_citation_that_never_reached_the_bibliography_stops_and_names_each_key(ctx, monkeypatch):
    log = (
        "Package natbib Warning: Citation `key_b' on page 3 undefined on input line 9.\n"
        "Package natbib Warning: Citation `key_a' on page 2 undefined on input line 5.\n"
        "Package natbib Warning: Citation `key_a' on page 4 undefined on input line 6.\n" + GOOD_LOG
    )
    Toolchain(monkeypatch, log=log)
    with pytest.raises(Stop) as stopped:
        _pdf.build(ctx)
    assert stopped.value.stage == "chapters"
    assert stopped.value.lines == [
        "Citation not in the bibliography: key_a",
        "Citation not in the bibliography: key_b",
    ]
    assert not (ctx.folder / "book.pdf").exists()


def test_a_figure_alone_on_a_page_and_the_latex_warnings_are_reported_not_fatal(ctx, monkeypatch):
    warnings = "".join(f"LaTeX Warning: Label w{n} multiply defined.\n" for n in range(10))
    log = "chitragupta float page: figure on page 4\n" + warnings + warnings + GOOD_LOG
    Toolchain(monkeypatch, log=log)
    outcome = _pdf.build(ctx)
    assert outcome.state == "warn"
    assert outcome.lines[0] == "chitragupta float page: figure on page 4"
    assert len(outcome.lines) == 1 + _pdf.SHOWN_WARNINGS
    assert outcome.lines[1] == "Label w0 multiply defined."


def test_a_missing_log_reads_as_empty(ctx):
    assert _pdf._read(ctx.folder, ".log") == ""


def test_every_tex_launch_runs_behind_the_projects_flags_read_fence_and_environment(
    ctx, monkeypatch
):
    toolchain = Toolchain(monkeypatch)
    _pdf.build(ctx)
    assert [argv[0] for argv, _ in toolchain.launches] == [
        "lualatex",
        "bibtexu",
        "lualatex",
        "lualatex",
    ]
    for argv, env in toolchain.launches:
        if argv[0] == "lualatex":
            assert argv[1:] == [
                *_pdf.tex_engine.engine_opts(),
                "-interaction=nonstopmode",
                "book.tex",
            ]
            assert "-no-shell-escape" in argv
            assert any(each.startswith("--lua=") for each in argv)
        else:
            assert argv == ["bibtexu", "book"]
        assert (env["openin_any"], env["max_print_line"]) == ("r", "1000")


def test_the_host_cannot_loosen_the_read_rules_of_a_launch(ctx, monkeypatch):
    monkeypatch.setenv("openin_any", "a")
    monkeypatch.setenv("max_print_line", "79")
    toolchain = Toolchain(monkeypatch)
    _pdf.build(ctx)
    assert {(env["openin_any"], env["max_print_line"]) for _, env in toolchain.launches} == {
        ("r", "1000")
    }


def test_a_long_undefined_key_on_one_unwrapped_log_line_is_still_found(ctx, monkeypatch):
    key = "x" * 45
    log = f"Package natbib Warning: Citation `{key}' on page 3 undefined on input line 9.\n"
    Toolchain(monkeypatch, log=log + GOOD_LOG)
    with pytest.raises(Stop) as stopped:
        _pdf.build(ctx)
    assert stopped.value.lines == [f"Citation not in the bibliography: {key}"]
