"""Write the technique catalogue into its docs pages.

    python -m scripts.render_repertoire            # renew every block
    python -m scripts.render_repertoire --check    # write nothing, exit 1 if a page is stale

The entries are in assets/profiles/writing/catalogue/. Only the text between
`<!-- catalogue: <kind> <prefix> -->` and `<!-- end catalogue -->` is written.
"""

import argparse
import re
import sys
import textwrap
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

from chitragupta.core.profile.catalogue import Catalogue, Mistake, Shape, Strain, Technique, load

REPO_ROOT = Path(__file__).resolve().parent.parent
PAGES = REPO_ROOT / "docs" / "communication-model" / "technical-repertoire" / "catalogue"
SHAPES_PAGE = "arcs"
WIDTH = 80

_START = re.compile(r"<!-- catalogue: ")
_END = "<!-- end catalogue -->"
_BLOCK = re.compile(rf"(<!-- catalogue: (\w+) (\w+) -->\n)(.*?)({_END})", re.DOTALL)


def _table(head: Sequence[str], marks: Sequence[str], rows: Iterable[Sequence[str]]) -> str:
    cells = [head, marks, *([cell.replace("|", "\\|") for cell in row] for row in rows)]
    return "\n".join(f"| {' | '.join(row)} |" for row in cells)


def _anchor(key: str) -> str:
    return f'<a id="{key.lower()}"></a>'


def _link(catalogue: Catalogue, key: str, page: str) -> str:
    home = next((stem for stem, ids in catalogue.pages.items() if key in ids), SHAPES_PAGE)
    return key if home == page else f"[{key}]({home}.md#{key.lower()})"


def _held(catalogue: Catalogue, prefix: str) -> list[Technique]:
    return [each for key, each in catalogue.techniques.items() if key[:2] == prefix]


def _techniques(catalogue: Catalogue, page: str, prefix: str) -> str:
    rows = []
    for key in catalogue.pages[page]:
        if key[:2] != prefix:
            continue
        if key in catalogue.aliases:
            alias = catalogue.aliases[key]
            link = _link(catalogue, alias.target, page)
            name, does = alias.name, f"As a beat of a section; defined as {link}"
            check = f"See {link}"
        else:
            _, name, does, check, *_ = catalogue.techniques[key]
        rows.append((f"{_anchor(key)}{key}", f"**{name}.** {does}", check))
    return _table(("ID", "Technique", "How to check it"), ("---",) * 3, rows)


def _strained(each: Technique, strain: Strain) -> str:
    rule = "it" if strain.rule in each.rules else strain.rule
    return f"; strains {rule}" + (f" if {strain.when}" if strain.when else "")


def _rules_cell(each: Technique) -> str:
    note = f" ({each.rules_note})" if each.rules_note else ""
    strains = "".join(_strained(each, strain) for strain in each.strains)
    return (", ".join(each.rules) or "none") + note + strains


def _rules(catalogue: Catalogue, page: str, prefix: str) -> str:
    head = ("ID", "Technique", "Project rules", "Check tier", "Reader effect", "Needs the author")
    rows = [
        (each.id, each.name, _rules_cell(each), each.tier, each.reader, each.needs)
        for each in _held(catalogue, prefix)
    ]
    return _table(head, ("---",) * 6, rows)


def _genres(catalogue: Catalogue, page: str, prefix: str) -> str:
    genres = ("Survey", "Thesis chapter", "Textbook chapter", "Tutorial", "Deep-research report")
    head = ("ID", *genres, "Digest", 'Rule behind each "must" and "must not"')
    rows = [
        (each.id, *each.fit.values(), each.because or "no rule speaks")
        for each in _held(catalogue, prefix)
    ]
    return _table(head, ("---", *(":---:",) * 6, "---"), rows)


def _wrapped(text: str, indent: str = "") -> str:
    return textwrap.fill(
        text, WIDTH, subsequent_indent=indent, break_long_words=False, break_on_hyphens=False
    )


def _shape(catalogue: Catalogue, page: str, each: Shape) -> str:
    steps = ", then ".join(_link(catalogue, key, page) for key in each.steps)
    points = (f"In IDs:** {steps}.", f"Use it when** {each.when}.", f"It costs:** {each.costs}")
    said = _wrapped(f"{_anchor(each.id)}**{each.id}, {each.name}.** {each.says}")
    return said + "\n\n" + "\n".join(_wrapped(f"- **{point}", "  ") for point in points)


def _shapes(catalogue: Catalogue, page: str, prefix: str) -> str:
    held = [each for key, each in catalogue.shapes.items() if key[:2] == prefix]
    return "\n\n".join(_shape(catalogue, page, each) for each in held)


def _mistake(each: Mistake) -> tuple[str, ...]:
    return (
        f"{_anchor(each.id)}{each.id}",
        each.name,
        each.compared,
        each.unmet,
        each.tier,
        each.today,
    )


def _mistakes(catalogue: Catalogue, page: str, prefix: str) -> str:
    head = ("ID", "Check", "What is compared", '"Unmet" means', "Tier")
    rows = [_mistake(each) for each in catalogue.mistakes.values()]
    return _table((*head, "What chitragupta checks today"), ("---",) * 6, rows)


KINDS: dict[str, Callable[[Catalogue, str, str], str]] = {
    "techniques": _techniques,
    "rules": _rules,
    "genres": _genres,
    "shapes": _shapes,
    "mistakes": _mistakes,
}


def _prefixes(catalogue: Catalogue) -> set[str]:
    held = (catalogue.techniques, catalogue.aliases, catalogue.shapes, catalogue.mistakes)
    return {key[:2] for each in held for key in each}


def rendered(catalogue: Catalogue, page: str, text: str) -> str:
    blocks = _BLOCK.findall(text)
    if not len(blocks) == len(_START.findall(text)) == text.count(_END):
        sys.exit(f"{page}.md: every block needs its own start and `{_END}`.")
    for _, kind, prefix, _, _ in blocks:
        if kind not in KINDS or prefix not in _prefixes(catalogue):
            sys.exit(f"{page}.md: there is no block `{kind} {prefix}`.")
    return _BLOCK.sub(
        lambda found: f"{found[1]}\n{KINDS[found[2]](catalogue, page, found[3])}\n\n{found[5]}",
        text,
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="write nothing, exit 1 if stale")
    check = parser.parse_args(argv).check
    catalogue, stale = load(), False
    for path in sorted(PAGES.glob("*.md")):
        text = path.read_text(encoding="utf-8")
        new = rendered(catalogue, path.stem, text)
        if new == text:
            continue
        stale = True
        if not check:
            path.write_text(new, encoding="utf-8", newline="\n")
        print(f"{path.name} {'is out of date' if check else 'written'}")
    return int(check and stale)


if __name__ == "__main__":
    sys.exit(main())
