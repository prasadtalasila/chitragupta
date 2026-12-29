import subprocess
from pathlib import Path

import pytest

from tests.conftest import add_citable


def _book_spec_of(request) -> str:
    text = getattr(request.module, "BOOK_SPEC", None)
    if text is None:
        pytest.fail(f"{request.module.__name__} requests a book but defines no BOOK_SPEC outline")
    return text


@pytest.fixture
def book_dir(isolated_config):
    return isolated_config.DRAFTS_DIR / "twins"


def write_book_spec(book_path: Path, text: str) -> Path:
    from chitragupta.core.draft import spec

    spec_file = spec.spec_path(book_path)
    spec_file.parent.mkdir(parents=True, exist_ok=True)
    spec_file.write_text(text, encoding="utf-8")
    book_path.mkdir(parents=True, exist_ok=True)
    return book_path


@pytest.fixture
def book(book_dir, request):
    return write_book_spec(book_dir, _book_spec_of(request))


@pytest.fixture
def example_ledger(ledger_con):
    add_citable(ledger_con, "smith_example_2024")
    return ledger_con


@pytest.fixture
def signed_book(book_dir, example_ledger, request):
    from chitragupta.core.draft.spec._commands import build_spec_sign

    write_book_spec(book_dir, _book_spec_of(request))
    build_spec_sign(str(book_dir))
    return book_dir


@pytest.fixture
def accepted_book(signed_book):
    from tests.core.draft import book_kit

    book_kit.write_units(signed_book)
    book_kit.accept_units(signed_book)
    return signed_book


def lualatex_book(directory) -> None:
    run = subprocess.run(
        ["lualatex", "-interaction=nonstopmode", "book.tex"],
        cwd=directory,
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0, run.stdout[-3000:]


SPEC_OUTLINE = """# Composable Digital Twins

- solutions: none
- reader: MSc students
- scope: composition, not deployment

## Part I: Foundations {#part-foundations}

### Chapter 1: What a twin is {#ch-what}

#### The model half {#sec-model}

Establish that a twin is a model plus a live data link.

#### The data half {#sec-data}

Establish the link, and why it is the hard half.
"""


SPEC_TWO_CHAPTERS = """# Composable Digital Twins

- solutions: none

## Part I: Foundations {#part-foundations}

### Chapter 1: What a twin is {#ch-what}

#### The model half {#sec-model}

Establish that a twin is a model plus a live data link.

### Chapter 2: What a twin costs {#ch-cost}

#### The bill {#sec-bill}

Establish who pays, and for which half.
"""


def edit_one_chapter(text):
    return text.replace("Establish who pays", "Establish precisely who pays")


def write_spec(book, text=SPEC_OUTLINE):
    from chitragupta.core.draft import spec

    path = spec.spec_path(book)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


ALIGN_SPEC = """# Composable Digital Twins

- solutions: none

## Part I: Foundations {#part-1}

### What a twin is {#ch-what}

#### The model half {#sec-model}

Establish the model.

#### The data half {#sec-data}

Establish the link.

#### Where the two meet {#sec-meet}

Establish the join.

### What a twin costs {#ch-cost}

#### What a twin costs {#ch-cost-only}

One chapter, one unit, drafted before this outline existed.
"""


UNIT_SPEC = """# Composable Digital Twins

- solutions: none

## Part I: Foundations {#part-foundations}

### The model half {#ch-model}

Establish that a twin is a model plus a live data link.

#### What a model is {#sec-model-what}

The modelling half.

#### What it leaves out {#sec-model-limits}

The abstraction half.

### The data half {#ch-data}

Establish the link, and why it is the hard half.

#### The link {#sec-data-link}

The wiring half.

#### Its failure modes {#sec-data-fail}

The unreliable half.
"""


UNIT_DECLARED = {
    "ch-model": ("What a model is", "What it leaves out"),
    "ch-data": ("The link", "Its failure modes"),
    "ch-cost": ("The bill",),
}


def write_unit_draft(book, unit_id, body=None):
    prose = body or "A paragraph citing @smith_example_2024.\n"
    text = f"# {unit_id}\n\n" + "".join(
        f"## {heading}\n\n{prose}\n" for heading in UNIT_DECLARED.get(unit_id, ())
    )
    path = book / f"{unit_id}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


MATTER_OUTLINE = """# Composable Twins

- solutions: none
- author: Prasad Talasila

## Front matter {#front}

### Preface {#preface}

Why this book exists. You write this page yourself.

## Part I {#part-i}

### What a twin costs {#ch-cost}

Declared at chapter level only.

### What a twin is {#ch-what}

#### The model half {#sec-model}

#### The data half {#sec-data}

## Appendices {#appendices}

### Installing the toolchain {#app-install}

## Back matter {#back}

### Glossary {#glossary}

### List of Symbols {#symbols}

### List of Figures {#figures}

### List of Tables {#tables}
"""


@pytest.fixture
def matter_book(isolated_config):
    from chitragupta.core.draft import spec

    path = isolated_config.DRAFTS_DIR / "twins"
    spec_file = spec.spec_path(path)
    spec_file.parent.mkdir(parents=True, exist_ok=True)
    spec_file.write_text(MATTER_OUTLINE, encoding="utf-8")
    path.mkdir(parents=True, exist_ok=True)
    return path


FRESH_OUTLINE = """# Composable Digital Twins

- solutions: none

## Part I: Foundations {#part-1}

### What a twin is {#ch-what}

#### The model half {#sec-model}

Establish the model.

#### The data half {#sec-data}

Establish the link.
"""


def make_spec_book(isolated_config, text):
    from chitragupta.core.draft import spec

    path = isolated_config.DRAFTS_DIR / "twins"
    spec_file = spec.spec_path(path)
    spec_file.parent.mkdir(parents=True, exist_ok=True)
    spec_file.write_text(text, encoding="utf-8")
    path.mkdir(parents=True, exist_ok=True)
    return path


@pytest.fixture
def fresh_book(isolated_config):
    return make_spec_book(isolated_config, FRESH_OUTLINE)


REGISTRY_SPEC = """# Composable Digital Twins

- solutions: none

## Part I: Foundations {#part-foundations}

### The model half {#ch-model}

Establish the model half.

#### What a model is {#sec-model-what}

The modelling half.

#### What it leaves out {#sec-model-limits}

The abstraction half.

### The data half {#ch-data}

Establish the data half.

#### The link {#sec-data-link}

The wiring half.

#### Its failure modes {#sec-data-fail}

The unreliable half.
"""


MODEL_UNIT = """A twin pairs a model with a link [@smith_example_2024].

See [the data half](#ch-data) for the other half.
"""


MODEL_GLOSSARY = "- **digital twin** -- a model paired with a live data link"


REGISTRY_DECLARED = {
    "ch-model": ("What a model is", "What it leaves out"),
    "ch-data": ("The link", "Its failure modes"),
}


def accept_unit(book, unit_id, body, glossary=None, math=None, symbols=()):
    from chitragupta.core.draft.unit._commands import build_unit_accept

    headings = "".join(f"## {heading}\n\n" for heading in REGISTRY_DECLARED.get(unit_id, ()))
    path = book / f"{unit_id}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# {unit_id}\n\n{headings}{body}", encoding="utf-8")
    if glossary is not None:
        write_unit_glossary(path, glossary)
    if math is not None:
        write_unit_math(path, math, symbols)
    build_unit_accept(str(book), unit_id, sources=[])
    return path


def write_unit_math(path, mapped, symbols=()):
    from chitragupta.core.draft import dossier

    math = dossier.dossier_dir(path) / "math.md"
    math.parent.mkdir(parents=True, exist_ok=True)
    lines = ["| ASCII | LaTeX |", "| --- | --- |"]
    lines += [f"| `{ascii_}` | `{latex}` |" for ascii_, latex in mapped.items()]
    if symbols:
        lines += ["", "## Symbols", "", "| Symbol | Meaning |", "| --- | --- |"]
        lines += [f"| `{symbol}` | {meaning} |" for symbol, meaning in symbols]
    math.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_unit_glossary(path, bullets):
    from chitragupta.core.draft import dossier

    dossier.init(path, "textbook")
    scope = dossier.dossier_dir(path) / "scope.md"
    head, _, _ = scope.read_text(encoding="utf-8").partition("## Glossary")
    scope.write_text(f"{head}## Glossary\n\n{bullets}\n", encoding="utf-8")
