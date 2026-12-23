"""Step 5: `book.tex` and `book.md`, composed from the outline. Writes no prose: every sentence
belongs to a unit.
"""

import shutil
from datetime import date

from chitragupta.core.draft import spec
from chitragupta.core.draft.book import _tex
from chitragupta.core.draft.book._context import Context, Outcome
from chitragupta.core.draft.book._markdown import PAGE_FILES, book_markdown
from chitragupta.core.draft.book._registries import INDEX_TERMS
from chitragupta.core.envelope import version

BOOK_TEX, BOOK_MD = "book.tex", "book.md"


def _copied(ctx: Context, name: str) -> bool:
    source = spec.spec_dir(ctx.book) / name
    if not source.is_file():
        return False
    shutil.copyfile(source, ctx.folder / name)
    return True


def _found(ctx: Context) -> _tex.Found:
    text = {unit: path.read_text(encoding="utf-8") for unit, path in ctx.fragments.items()}
    copied = {name for name in ("preamble.tex", "copyright.tex") if _copied(ctx, name)}
    read = [(ctx.folder / name).read_text(encoding="utf-8") for name in copied]
    return _tex.Found(
        libraries=ctx.libraries,
        includes=ctx.includes,
        index=ctx.index_terms and (ctx.folder / INDEX_TERMS).is_file(),
        preamble="preamble.tex" in copied,
        copyright="copyright.tex" in copied,
        pages={page for page, name in PAGE_FILES.items() if (ctx.folder / name).is_file()},
        figures=any(_tex.has_captioned_figure(each) for each in text.values()),
        tables=any(_tex.has_captioned_table(each) for each in text.values()),
        citations=any(_tex.has_citation(each) for each in [*text.values(), *read]),
    )


def compose(ctx: Context) -> Outcome:
    found = _found(ctx)
    ctx.cites = found.citations
    build_line = (
        f"Built {date.today().isoformat()} \\textperiodcentered{{}} outline "
        f"{ctx.plan.outline_digest} \\textperiodcentered{{}} chitragupta {version()}"
    )
    lines = [
        *_tex.preamble(ctx.plan, ctx.author, build_line, found),
        "",
        *_tex.body(ctx.plan, found),
    ]
    (ctx.folder / BOOK_TEX).write_text("\n".join(lines) + "\n", encoding="utf-8")
    (ctx.folder / BOOK_MD).write_text(
        book_markdown(ctx.plan, ctx.author, found.pages), encoding="utf-8"
    )
    placed = sum(len(part.entries) for part in ctx.plan.parts)
    return Outcome("ok", f"{placed} outline entries placed under {len(ctx.plan.parts)} parts")
