"""The four registries `registry build` writes, as Markdown tables."""

from pathlib import Path

from chitragupta.core.draft.registry import registry_dir

# The review layer's rule: a file found on disk months later cannot rely
# on its reader having read the documentation.
_BANNER = (
    "<!-- Derived from the accepted units by a deterministic pass. "
    "Evidence for a judgement, not a verdict: nothing here blocks "
    "anything. See docs/WRITE-A-BOOK.md. -->"
)

_FILES = {
    "terms.md": ("term", "defined in", "definition"),
    "symbols.md": ("symbol", "meaning", "defined in"),
    "claims.md": ("claim", "unit", "citekeys"),
    "xrefs.md": ("from", "target", "resolves"),
}


def _cell(value) -> str:
    """A table cell, with any `|` escaped as the dossier's `_ROW_SPLIT`
    expects."""
    return str(value).replace("|", r"\|")


def _table(headers, rows) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(_cell(cell) for cell in row) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def meaning_cell(row: dict) -> str:
    if row["kind"] == "link":
        return f"**{row['text']}**" + (f", {row['note']}" if row["note"] else "")
    if row["kind"] == "see":
        return f"see {row['text']}"
    return row["text"]


def _rows(name: str, built: dict) -> list[tuple]:
    if name == "terms.md":
        return [(row["term"], row["unit"], row["definition"]) for row in built["terms"]]
    if name == "symbols.md":
        return [(row["symbol"], meaning_cell(row), row["unit"]) for row in built["symbols"]]
    if name == "claims.md":
        return [(row["claim"], row["unit"], " ".join(row["citekeys"])) for row in built["claims"]]
    return [
        (row["from"], row["target"], "yes" if row["resolves"] else "no") for row in built["xrefs"]
    ]


def coverage(accepted: list[str], skipped: list[str]) -> str:
    line = f"{len(accepted)} of {len(accepted) + len(skipped)} unit(s) accepted and read."
    if skipped:
        line += " Not read, because not accepted: " + ", ".join(skipped) + "."
    return line


def write(book, built: dict) -> list[Path]:
    written = []
    directory = registry_dir(book)
    directory.mkdir(parents=True, exist_ok=True)
    for name, headers in _FILES.items():
        path = directory / name
        # No timestamp: a diff of content/specs/ is a diff of the book.
        path.write_text(
            f"# {name.removesuffix('.md')}\n\n{_BANNER}\n\n"
            f"{coverage(built['accepted'], built['skipped'])}\n\n"
            f"{_table(headers, _rows(name, built))}",
            encoding="utf-8",
        )
        written.append(path)
    return written
