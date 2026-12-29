"""Proposing new acronym vocabulary entries from a draft's glossary and its own prose, and, on
request, writing them.
"""

import tomllib
from pathlib import Path

from chitragupta.core import acronyms
from chitragupta.core import config, results
from chitragupta.core.config_path import require_files
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.dossier_files import DossierError
from chitragupta.core.draft.dossier._glossary import glossary_terms
from chitragupta.core.draft.dossier._upkeep_words import NO_FILE, acronyms_said
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Positional


def suggest_acronyms(draft: Path) -> dict[str, str]:
    """The glossary wins on a shared acronym. Never writes: this proposes and a human accepts with
    an explicit `--apply`, never inside an unattended pass.
    """
    body = draft.read_text(encoding="utf-8") if draft.is_file() else ""
    merged = {**acronyms.body_candidates(body, latex=is_latex(draft)), **glossary_terms(draft)}
    # A definition wrapped onto a second line is one value, and a TOML string holds no newline.
    return {key: " ".join(value.split()) for key, value in acronyms.suggest(merged).items()}


class NoUserAcronymsFile(RuntimeError):
    """Raised instead of writing: with `[style].acronyms` unset the target would be the vendored,
    git-tracked file, committing one user's vocabulary for every clone.
    """


def no_file() -> bool:
    return config.ACRONYMS_PATH == config.ACRONYMS_DEFAULT_PATH


def _toml_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def apply_suggestions(draft: Path) -> dict[str, str]:
    """Returns what was written (`{}` if nothing new). Raises `NoUserAcronymsFile` if
    `[style].acronyms` is unset. Validated with `tomllib` before touching disk.
    """
    if no_file():
        raise NoUserAcronymsFile(
            "[style].acronyms is not set, so there is no user file to "
            "write to -- only the vendored assets/style/acronyms.toml. "
            "Copy assets/style/acronyms.toml.example to "
            "content/acronyms.toml, point [style].acronyms at it in "
            "config.toml, and re-run with --apply."
        )
    candidates = suggest_acronyms(draft)
    if not candidates:
        return {}
    path = config.ACRONYMS_PATH
    is_new = not path.is_file()
    lines = []
    if is_new:
        lines.append(
            "# Your own acronym vocabulary -- merged over the vendored "
            "floor in assets/style/acronyms.toml. See "
            "assets/style/README.md.\n"
        )
    for acronym, expansion in sorted(candidates.items()):
        lines.append(f'{acronym} = "{_toml_escape(expansion)}"\n')
    existing = "" if is_new else path.read_text(encoding="utf-8")
    # Nothing here could undo a bad write.
    try:
        tomllib.loads(existing + "".join(lines))
    except tomllib.TOMLDecodeError as exc:
        raise DossierError(
            f"{path} would not be valid TOML with these entries ({exc}); nothing was written."
        ) from exc
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.writelines(lines)
    return candidates


class DossierAcronymsSuggestPayload(Envelope, results.Noted):
    """`refused`: why `--apply` wrote nothing (no `[style].acronyms`); it
    still exits 0, since only a person at a terminal reads this."""

    apply: bool
    path: str
    acronyms: dict[str, str]
    refused: str | None
    said: str


ACRONYMS_SUGGEST = Invocation(
    "draft dossier acronyms-suggest", Positional("draft", kind="path"), Flag("apply", "--apply")
)


@results.command(ACRONYMS_SUGGEST)
def build_dossier_acronyms_suggest(
    draft: str, *, apply: bool = False
) -> DossierAcronymsSuggestPayload:
    require_files("acronyms-suggest", [draft])
    path = Path(draft)
    refused = None
    if not apply:
        found = suggest_acronyms(path)
    else:
        try:
            found = apply_suggestions(path)
        except NoUserAcronymsFile as exc:
            found, refused = {}, str(exc)
    return DossierAcronymsSuggestPayload(
        apply=apply,
        path=str(config.ACRONYMS_PATH),
        acronyms=found,
        refused=refused,
        said=NO_FILE if refused else acronyms_said(len(found), added=apply),
    )
