"""`dossier set-language`: recording a draft's dialect tag so `chitragupta.draft style` can check
prose against it.
"""

import re
from pathlib import Path

from chitragupta.core.failures import decoded
from chitragupta.core.progname import prog_for
from chitragupta.core import results
from chitragupta.core._journal_steps import write_unchanged
from chitragupta.core.draft.dossier_files import SCOPE_MD, dossier_dir
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import NotFound, Refusal

# A BCP-47 tag's shape, not the checker's list: a true declaration must be recordable before any
# style rule exists for it.
_LANGUAGE_TAG = re.compile(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*")


_LANGUAGE_LINE = re.compile(r"^- language:.*$", re.MULTILINE)
_SECTION = re.compile(r"^## ", re.MULTILINE)


def read_scope(path: Path) -> tuple[str, str, bytes]:
    """LF text, the line ending to write it back with, and the bytes read: `read_text` and
    `write_text` would turn a CRLF `scope.md` into LF.
    """
    held = path.read_bytes()
    raw = decoded(held, path)
    return raw.replace("\r\n", "\n"), "\r\n" if "\r\n" in raw else "\n", held


def write_scope(path: Path, text: str, ending: str, held: bytes) -> None:
    data = text.replace("\n", ending).encode("utf-8")
    write_unchanged("The change to scope.md", path, held, data)


def header_end(text: str) -> int:
    """Where the header bullets end: a `- key:` bullet under a `##` section is the author's."""
    found = _SECTION.search(text)
    return found.start() if found else len(text)


def check_language(tag: str) -> None:
    if not _LANGUAGE_TAG.fullmatch(tag):
        raise ValueError(
            f"{tag!r} is not a BCP-47 language tag. Expected a form like en-GB, en-US or en-IN."
        )


def set_language(draft: Path, tag: str) -> Path:
    """Older dossiers lack the line, so it is then inserted after `- genre:`."""
    check_language(tag)
    scope = dossier_dir(draft) / SCOPE_MD
    if not scope.is_file():
        raise FileNotFoundError(
            f"No scope.md for {draft}. Run `{prog_for('draft')} dossier init "
            f"{draft} --genre <genre>` first."
        )
    text, ending, held = read_scope(scope)
    end = header_end(text)
    head, rest = text[:end], text[end:]
    line = f"- language: {tag}"
    if _LANGUAGE_LINE.search(head):
        head = _LANGUAGE_LINE.sub(line, head, count=1)
    else:
        head = (
            head.replace("- genre:", f"{line}\n- genre:", 1)
            if "- genre:" in head
            else head.replace("# Scope\n", f"# Scope\n\n{line}\n", 1)
        )
    write_scope(scope, head + rest, ending, held)
    return scope


class DossierSetLanguagePayload(Envelope, results.Noted):
    language: str
    scope: str


SET_LANGUAGE = Invocation(
    "draft dossier set-language", Positional("draft", kind="path"), Positional("language")
)


@results.command(SET_LANGUAGE)
def build_dossier_set_language(draft: str, language: str) -> DossierSetLanguagePayload:
    try:
        scope = set_language(Path(draft), language)
    except UnicodeDecodeError:
        raise
    except ValueError as exc:
        raise Refusal(str(exc)) from exc
    except FileNotFoundError as exc:
        raise NotFound(str(exc)) from exc
    return DossierSetLanguagePayload(language=language, scope=str(scope))
