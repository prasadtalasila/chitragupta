import shutil

import pytest
import yaml

from chitragupta.core.draft.style import check as style_check
from chitragupta.core.draft.style._preference_rules import PROTECTED, REPORTED, SILENCEABLE
from chitragupta.core.draft.style._rules import _ALWAYS_REVIEW
from chitragupta.core.draft.style._vendored import SECTIONS
from tests.conftest import REPO_ROOT

STYLES = REPO_ROOT / "assets" / "vale" / "styles"


def _rule_path(rule):
    style, name = rule.split(".")
    return STYLES / style / f"{name}.yml"


def test_every_review_rule_is_silenceable_or_protected():
    assert set(SILENCEABLE) | PROTECTED == set(_ALWAYS_REVIEW) | set(SECTIONS)
    assert not set(SILENCEABLE) & PROTECTED


@pytest.mark.parametrize("rule", sorted(set(SILENCEABLE) | PROTECTED))
def test_each_rule_named_is_a_rule_file(rule):
    assert _rule_path(rule).is_file()


def test_every_silenceable_rule_has_a_phrase():
    assert all(phrase.strip() == phrase and phrase for phrase in SILENCEABLE.values())


def _replacements():
    found = set()
    for path in STYLES.glob("*/*.yml"):
        rule = yaml.safe_load(path.read_text(encoding="utf-8"))
        if (rule.get("action") or {}).get("name") == "replace":
            for target in rule["swap"].values():
                found.update(target.split("|"))
    return sorted(found)


@pytest.mark.skipif(shutil.which("vale") is None, reason="vale not installed")
def test_reported_is_what_vale_reports():
    words = _replacements()
    text = "\n\n".join(f"We saw {word} here." for word in words) + "\n"
    reported = set()
    for language in ("en-GB", "en-US", "en-IN"):
        for finding in style_check.run_vale_text(text, language):
            reported.add(words[(finding["Line"] - 1) // 2])
    assert len(words) == 502
    assert reported == REPORTED
