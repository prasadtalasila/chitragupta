"""Which rules `draft style` runs, and how a finding may be repaired."""

from chitragupta.core.draft.style._acronym_case import findings as acronym_case_findings
from chitragupta.core.draft.style._acronym_drift import findings as acronym_drift_findings
from chitragupta.core.draft.style._acronym_repeat import findings as acronym_repeat_findings
from chitragupta.core.draft.style._argument import findings as argument_findings
from chitragupta.core.draft.style._bare_citekeys import findings as bare_citekey_findings
from chitragupta.core.draft.style.check_blocks import findings as check_block_findings
from chitragupta.core.draft.style._equations import findings as equation_findings
from chitragupta.core.draft.style._figures import findings as figure_findings
from chitragupta.core.draft.style._headings import findings as heading_findings
from chitragupta.core.draft.style._key_terms import findings as key_term_findings
from chitragupta.core.draft.style._tables import findings as table_findings
from chitragupta.core.draft.style._typeset import findings as typeset_findings
from chitragupta.core.draft.style._vendored import SECTIONS

# Every Python-side rule, in report order. tests/core/draft/style/test_style_check.py fails on a
# module of this package that defines `findings` and is missing here, as it would run nowhere.
PYTHON_CHECKS = (
    acronym_drift_findings,
    acronym_case_findings,
    acronym_repeat_findings,
    table_findings,
    figure_findings,
    equation_findings,
    typeset_findings,
    heading_findings,
    bare_citekey_findings,
    argument_findings,
    key_term_findings,
    check_block_findings,
)

# An unknown tag disables dialect checking rather than guessing. en-IN is not en-GB: British
# English accepts Oxford -ize, Indian English prefers -ise.
_DIALECT_GB = "chitragupta.DialectGB"
_DIALECT_US = "chitragupta.DialectUS"
_DIALECT_IN = "chitragupta.DialectIN"

DIALECT_RULES = {
    "en-GB": _DIALECT_GB,
    "en-US": _DIALECT_US,
    "en-IN": (_DIALECT_GB, _DIALECT_IN),
}

_ALL_DIALECT_RULES = (_DIALECT_GB, _DIALECT_US, _DIALECT_IN)

# Where a dialect is the author's own statement; `config.toml` is a host preference.
_AUTHOR_SOURCES = ("scope.md", "--language")

# Rules whose every finding needs a reader: the match may be a legitimate use, or the repair
# rewrites a sentence around its claim.
_ALWAYS_REVIEW = (
    "chitragupta.Just",
    "chitragupta.BorrowedAuthority",
    "chitragupta.DeepSaying",
    "chitragupta.Inflated",
    "chitragupta.KnowledgeLimit",
    "chitragupta.PlainVerbs",
    "chitragupta.RunUp",
    "chitragupta.Strawman",
    "chitragupta.Amplifiers",
    "chitragupta.Qualifiers",
    "chitragupta.AttributedMetadiscourse",
    "chitragupta.GenericOpening",
    "chitragupta.OpinionMarkers",
    "chitragupta.EffectSize",
    "chitragupta.DashOveruse",
    "chitragupta.BlockListColon",
    "chitragupta.VagueGap",
    "chitragupta.LightVerbsGeneric",
    "chitragupta.LongWord",
    "chitragupta.Agentless",
    "chitragupta.TrailingHedge",
    "chitragupta.DoubleNegative",
    "chitragupta.ObservedAtEnd",
    "chitragupta.ChainedWhich",
    "chitragupta.SentenceNumeral",
    "chitragupta.PositionalRef",
    "chitragupta.Exclamation",
    "chitragupta.EmptyAmplifiers",
    "chitragupta.InlineListColon",
)


def with_repair(findings: "list[dict]", language_source: str) -> "list[dict]":
    """`"review"` for: a dialect finding when the dialect did not come from the author; one whose
    match starts with a capital, as it may be a proper name; `_ALWAYS_REVIEW`; and every vendored
    rule. Every other Vale rule is `"edit"`.
    """
    for finding in findings:
        dialect = finding["rule"] in _ALL_DIALECT_RULES
        vendored = finding["rule"] in SECTIONS
        review = (
            finding["rule"] in _ALWAYS_REVIEW
            or vendored
            or (
                dialect
                and (language_source not in _AUTHOR_SOURCES or finding["match"][:1].isupper())
            )
        )
        finding["repair"] = "review" if review else "edit"
    return findings
