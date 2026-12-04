"""`scope.md`'s `- style:` line, the one place `dossier init --style-from` and
`dossier style --from` record where a style came from (#1181)."""

import re
from pathlib import Path

from chitragupta.core.draft.dossier import SCOPE_MD, dossier_dir
from chitragupta.core.draft.dossier._style_doc import StyleDoc

_STYLE_LINE = re.compile(r"^- style:.*$", re.MULTILINE)
_LANGUAGE_LINE = re.compile(r"^- language:.*$", re.MULTILINE)
_BULLETS = re.compile(r"(?:^- .*\n?)+", re.MULTILINE)


def source_line(doc: StyleDoc) -> str:
    return f"{doc.source} ({len(doc.papers)} papers)"


def record_style(draft: Path, line: str) -> None:
    """Make `scope.md`'s `- style:` line `line`: replaced if present, else
    placed after `- language:`, else after the header bullets."""
    scope = dossier_dir(draft) / SCOPE_MD
    text = scope.read_text(encoding="utf-8")
    if _STYLE_LINE.search(text):
        text = _STYLE_LINE.sub(lambda _: line, text, count=1)
    elif _LANGUAGE_LINE.search(text):
        text = _LANGUAGE_LINE.sub(lambda found: f"{found.group(0)}\n{line}", text, count=1)
    else:
        bullets = _BULLETS.search(text)
        end = bullets.end() if bullets else len(text)
        lead = "" if text[:end].endswith("\n") else "\n"
        text = f"{text[:end]}{lead}{line}\n{text[end:]}"
    scope.write_text(text, encoding="utf-8")
