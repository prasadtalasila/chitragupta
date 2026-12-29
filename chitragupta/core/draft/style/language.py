"""Which dialect a draft's prose is checked against."""

from pathlib import Path

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.style._rules import _ALL_DIALECT_RULES, DIALECT_RULES

PROFILE_RULES = ("profile.We", "profile.Passive", "profile.SentenceCase", "profile.TitleCase")
PROFILE_FILTER = '.Name startsWith "profile."'


def language_of(draft: Path) -> str | None:
    """None covers no dossier, no `language:` line, and `init`'s "not settled" placeholder: each
    means nobody chose a dialect.
    """
    try:
        scope = dossier.dossier_dir(draft) / dossier.SCOPE_MD
    except dossier.DossierError:
        return None  # a draft outside content/ has no dossier path to compute
    if not scope.is_file():
        return None
    for line in scope.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped.startswith("- language:"):
            continue
        value = stripped.split(":", 1)[1].strip()
        # Matched by prefix, as the placeholder contains real tags and "not" itself passes for a
        # BCP-47 subtag.
        if value.lower().startswith("not settled"):
            return None
        tag = value.split()[0] if value else ""
        # Returned even with no rules for it: "recorded, nothing to check it with" differs from
        # "nobody chose one".
        return tag or None
    return None


def resolve_language(draft: Path, override: str | None = None) -> tuple[str | None, str]:
    """Flag, then the draft's recorded property, then the host default. The source travels with the
    tag so a host-wide default never looks like a dialect the draft declared.
    """
    if override:
        return override, "--language"
    recorded = language_of(draft)
    if recorded:
        return recorded, "scope.md"
    if config.STYLE_LANGUAGE:
        return config.STYLE_LANGUAGE, "config.toml"
    return None, "nothing"


def rules_left_out(language: str | None) -> list[str]:
    """The dialect rules a check in `language` does not run."""
    wanted = DIALECT_RULES.get(language or "", ())
    if isinstance(wanted, str):
        wanted = (wanted,)
    return [rule for rule in _ALL_DIALECT_RULES if rule not in wanted]


def rule_filter(language: str | None) -> str:
    """Written as exclusions so a rule added later is on by default; an inclusion list would
    silently disable a forgotten one.
    """
    excluded = [*rules_left_out(language), *PROFILE_RULES]
    return " and ".join(f'.Name != "{rule}"' for rule in excluded)
