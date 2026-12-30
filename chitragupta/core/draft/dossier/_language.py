"""`dossier set-language`: recording a draft's dialect tag so `chitragupta.draft style` can check
prose against it.
"""

import re
from pathlib import Path

from chitragupta.core.progname import prog_for
from chitragupta.core import results
from chitragupta.core.draft.dossier_files import SCOPE_MD, dossier_dir
from chitragupta.core.draft.scope_md import header_end, hold, with_line
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import NotFound, Refusal

# A BCP-47 tag's shape, not the checker's list: a true declaration must be recordable before any
# style rule exists for it.
_LANGUAGE_TAG = re.compile(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*")


def _place(text: str, line: str) -> str:
    end = header_end(text)
    head, rest = text[:end], text[end:]
    if "- genre:" in head:
        return head.replace("- genre:", f"{line}\n- genre:", 1) + rest
    return head.replace("# Scope\n", f"# Scope\n\n{line}\n", 1) + rest


def check_language(tag: str) -> None:
    if not _LANGUAGE_TAG.fullmatch(tag):
        raise ValueError(
            f"{tag!r} is not a BCP-47 language tag. Expected a form like en-GB, en-US or en-IN."
        )


def set_language(draft: Path, tag: str) -> Path:
    """Older dossiers lack the line, so it is then inserted before `- genre:`."""
    check_language(tag)
    scope = dossier_dir(draft) / SCOPE_MD
    if not scope.is_file():
        raise FileNotFoundError(
            f"No scope.md for {draft}. Run `{prog_for('draft')} dossier init "
            f"{draft} --genre <genre>` first."
        )
    held = hold(scope.parent)
    text = with_line(held.lf(), "language", f"- language: {tag}", _place)
    held.save_lf("The change to scope.md", text)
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
