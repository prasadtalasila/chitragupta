"""What an assembled book pulls in, and where its own citekeys come from. `book.tex` is structure
only and holds no citekey, so omitting a unit drops every source only it stood on. Citekeys in
included non-unit files entered outside any record, which `appeared` reports.
`core/draft/render_output/_figures.py` owns include spelling and the no-escape rule.
"""

import re
from pathlib import Path

from chitragupta.core.markup.tex_comments import strip_comments
from chitragupta.core.draft.render_output._assets import _URI_SCHEME_RE
from chitragupta.core.draft.render_output._figures import _local_tex_include_refs, _resolve_sibling

_MD_LINK = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)\)")
# Not nested: an inner `\if...\fi` ends the skip early, which over-reports what is included.
_IFFALSE = re.compile(r"\\iffalse\b.*?\\fi\b", re.DOTALL)

# Suffixes a bare include may leave off; `.def` for a book assembled before citations were
# deferred, `.md` for a unit drafted as Markdown.
_SUFFIXES = (".tex", ".md", ".def")


def references(text: str) -> list[str]:
    """URI-scheme links are dropped: a URL reported "not found on disk" would be noise. An include
    the build skips (commented out, or under `\\iffalse`) is not one; a Markdown link keeps its `%`.
    """
    built = _IFFALSE.sub("", strip_comments(text))
    found: list[str] = []
    for target in _local_tex_include_refs(built) + _MD_LINK.findall(text):
        if target and not _URI_SCHEME_RE.match(target) and target not in found:
            found.append(target)
    return found


def _resolve(book: Path, target: str) -> Path | None:
    """`_resolve_sibling` keeps the absolute and `..`-escape refusals."""
    direct = _resolve_sibling(book, target)
    if direct is not None:
        return direct
    for suffix in _SUFFIXES:
        with_suffix = _resolve_sibling(book, f"{target}{suffix}")
        if with_suffix is not None:
            return with_suffix
    return None


def split(
    book: Path, text: str, unit_ids: set[str]
) -> tuple[set[str], list[tuple[str, str]], list[str]]:
    """An include is a unit when its stem is an acceptance unit id, but it must still resolve: an id
    match alone would report a deleted chapter as included (#496). An include that resolves to no
    file, or to an undecodable one, is returned as unread, never dropped, so the report claims no
    coverage it lacks.
    """
    included: set[str] = set()
    others: list[tuple[str, str]] = []
    unread: list[str] = []
    for target in references(text):
        stem = Path(target).stem
        resolved = _resolve(book, target)
        if resolved is None:
            unread.append(target)
            continue
        if stem in unit_ids:
            included.add(stem)
            continue
        try:
            others.append((resolved.name, resolved.read_text(encoding="utf-8")))
        except UnicodeDecodeError:
            unread.append(target)
    return included, others, unread
