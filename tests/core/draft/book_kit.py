from pathlib import Path

from chitragupta.core.draft import unit as units
from chitragupta.core.draft.book._context import Context
from chitragupta.core.draft.book._plan import read_plan
from chitragupta.core.draft.book._status import Status
from chitragupta.core.draft.book._types import AssembleOptions
from chitragupta.core.draft.spec._pipeline import book_tex
from chitragupta.core.draft.unit._commands import build_unit_accept

OUTLINE = """# Composable Twins

- solutions: none
- author: Prasad Talasila

## Front matter {#front}

### Preface {#preface}

Why this book exists.

## Part I: Foundations {#part-i}

### What a twin costs {#ch-cost}

Declared at chapter level only.

### What a twin is {#ch-what}

#### The model half {#sec-model}

#### The data half {#sec-data}

### One chapter, one section {#ch-one}

#### One chapter, one section {#sec-one}

## Appendices {#appendices}

### Installing the toolchain {#app-install}

## Back matter {#back}

### Glossary {#glossary}

### List of Symbols {#symbols}

### List of Figures {#figures}

### List of Tables {#tables}

### Index {#index}
"""

UNITS = ("preface", "ch-cost", "ch-what", "sec-one", "app-install")
PROSE = "A paragraph citing @smith_example_2024.\n"


SECTIONS = {"ch-what": ("The model half", "The data half")}


def write_units(book: Path, names=UNITS, body: str = PROSE) -> None:
    for name in names:
        parts = "".join(f"## {heading}\n\n{body}\n" for heading in SECTIONS.get(name, ()))
        (book / f"{name}.md").write_text(f"# {name}\n\n{body}\n{parts}", encoding="utf-8")


def accept_units(book: Path, names=UNITS) -> None:
    for name in names:
        build_unit_accept(str(book), name, sources=[])


def context(book: Path, *, author="A. Author", pdf=True, previous=None, **options) -> Context:
    plan = read_plan(book)
    folder = book_tex(book).parent
    folder.mkdir(parents=True, exist_ok=True)
    chosen = AssembleOptions(author=author, pdf=pdf, style=False, verbatim=False)
    chosen.update(options)
    status = Status(str(book), folder, str(folder), chosen)
    return Context(
        book=book,
        folder=folder,
        plan=plan,
        author=author or "",
        pdf=pdf,
        status=status,
        previous=previous,
    )


def draft(book: Path, unit: str) -> Path:
    return units.draft_path(book, unit)


def stub_toolchain(monkeypatch) -> list[str]:
    import re
    from types import SimpleNamespace

    from chitragupta.core.draft.book import _formats, _fragments, _pdf, _split

    calls: list[str] = []

    def fragment(request):
        path = request.input_path
        folder = book_tex(Path(path).parent).parent
        target = folder / f"{Path(path).stem}.tex"
        target.parent.mkdir(parents=True, exist_ok=True)
        stem = Path(path).stem
        sections = "".join(f"\\section{{{title}}}\n" for title in SECTIONS.get(stem, ()))
        target.write_text(
            f"\\chapter{{{stem}}}\nBody \\citep{{smith_example_2024}}.\n{sections}",
            encoding="utf-8",
        )
        return target

    def format_(request):
        out = Path(request.output_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / f"{Path(request.input_path).stem}.{request.output_format}").write_text(
            "x", encoding="utf-8"
        )

    def tex(argv, cwd, **options):
        calls.append(argv[0])
        if argv[0] == "lualatex":
            book = (cwd / "book.tex").read_text(encoding="utf-8")
            names = [
                name
                for name in re.findall(r"\\input\{([^}]+)\}", book)
                if name not in ("preamble", "copyright", "glossary", "notation")
                and not name.startswith("chitragupta-")
            ]
            aux = "".join(
                f"\\zref@newlabel{{cg-start-{name}}}{{\\default{{1}}\\abspage{{{2 * n + 1}}}}}\n"
                f"\\zref@newlabel{{cg-end-{name}}}{{\\default{{1}}\\abspage{{{2 * n + 2}}}}}\n"
                for n, name in enumerate(names)
            )
            (cwd / "book.aux").write_text(aux, encoding="utf-8")
            (cwd / "book.log").write_text(
                f"Output written on book.pdf ({2 * len(names) + 1} pages, 9 bytes).\n", "utf-8"
            )
            (cwd / "book.pdf").write_bytes(b"%PDF")
        elif argv[0] == "bibtexu":
            (cwd / "book.blg").write_text("Done.\n", encoding="utf-8")
        return SimpleNamespace(returncode=0)

    def poppler(argv, **options):
        if argv[0] == "pdfseparate":
            pattern = Path(argv[6])
            for page in range(int(argv[2]), int(argv[4]) + 1):
                (pattern.parent / f"page-{page}.pdf").write_bytes(b"page")
        else:
            Path(argv[-1]).write_bytes(b"pdf")

    monkeypatch.setattr(_fragments, "render_draft", fragment)
    monkeypatch.setattr(_formats, "render_draft", format_)
    for module in (_pdf, _split):
        monkeypatch.setattr(module.programs, "resolve_program", lambda name: f"/bin/{name}")
        monkeypatch.setattr(module.programs, "require_program", lambda name: name)
    monkeypatch.setattr(_pdf, "_run", tex)
    monkeypatch.setattr(_pdf, "build_registry_index", lambda book, idx: {"entries": 3})
    monkeypatch.setattr(_split, "_run", poppler)
    return calls
