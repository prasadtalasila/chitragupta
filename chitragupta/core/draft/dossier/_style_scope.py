"""`scope.md`'s `- style:` line, the one place that records where a style came from."""

import re
from pathlib import Path

from chitragupta.core.draft.dossier_files import SCOPE_MD, dossier_dir
from chitragupta.core.draft.dossier._language import header_end, read_scope, write_scope
from chitragupta.core.draft.dossier._style_doc import StyleDoc

_STYLE_LINE = re.compile(r"^- style:.*$", re.MULTILINE)
_LANGUAGE_LINE = re.compile(r"^- language:.*$", re.MULTILINE)
_BULLETS = re.compile(r"(?:^- .*\n?(?:^[ \t]+\S.*\n?)*)+", re.MULTILINE)


def source_line(doc: StyleDoc) -> str:
    return f"{doc.source} ({len(doc.papers)} papers)"


def record_style(draft: Path, line: str) -> None:
    """Replaced if the header has it, else placed after `- language:`, else after the header
    bullets.
    """
    scope = dossier_dir(draft) / SCOPE_MD
    text, ending, held = read_scope(scope)
    end = header_end(text)
    head, rest = text[:end], text[end:]
    if _STYLE_LINE.search(head):
        text = _STYLE_LINE.sub(lambda _: line, head, count=1) + rest
    elif _LANGUAGE_LINE.search(head):
        text = _LANGUAGE_LINE.sub(lambda found: f"{found.group(0)}\n{line}", head, count=1) + rest
    else:
        bullets = _BULLETS.search(head)
        end = bullets.end() if bullets else len(text)
        lead = "" if text[:end].endswith("\n") else "\n"
        text = f"{text[:end]}{lead}{line}\n{text[end:]}"
    write_scope(scope, text, ending, held)
