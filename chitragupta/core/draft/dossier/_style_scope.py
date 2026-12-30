"""`scope.md`'s `- style:` line, the one place that records where a style came from."""

import re
from pathlib import Path

from chitragupta.core.draft.dossier_files import dossier_dir
from chitragupta.core.draft.dossier._style_doc import StyleDoc
from chitragupta.core.draft.scope_md import header_end, hold, with_line

_LANGUAGE_LINE = re.compile(r"^- language:.*$", re.MULTILINE)
_BULLETS = re.compile(r"(?:^- .*\n?(?:^[ \t]+\S.*\n?)*)+", re.MULTILINE)


def source_line(doc: StyleDoc) -> str:
    return f"{doc.source} ({len(doc.papers)} papers)"


def _place(text: str, line: str) -> str:
    """After `- language:`, else after the header bullets."""
    end = header_end(text)
    language = _LANGUAGE_LINE.search(text, 0, end)
    if language:
        return f"{text[: language.end()]}\n{line}{text[language.end() :]}"
    bullets = _BULLETS.search(text[:end])
    end = bullets.end() if bullets else len(text)
    lead = "" if text[:end].endswith("\n") else "\n"
    return f"{text[:end]}{lead}{line}\n{text[end:]}"


def record_style(draft: Path, line: str) -> None:
    held = hold(dossier_dir(draft))
    held.save_lf("The change to scope.md", with_line(held.lf(), "style", line, _place))
