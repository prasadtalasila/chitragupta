import pytest

from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import _draft_fingerprint, _figure_conventions
from chitragupta.core.draft.dossier._argument import argument_fields
from chitragupta.core.draft.dossier._language import set_language
from chitragupta.core.draft.dossier._style_scope import record_style

HEADER = (
    "# Scope\n\n- genre: survey\n- draft: content/drafts/survey.md\n"
    "- key_terms:\n  - twin\n  - shadow\n- objections:\n  - too slow -> One\n"
)
AUTHORED = "## Covers\n\n- style: the register of the field\n- language: of the plant floor\n"


def _scope_path(draft):
    return dossier.dossier_dir(draft) / "scope.md"


@pytest.fixture
def scoped(drafts_survey):
    dossier.init(drafts_survey, "survey")
    _scope_path(drafts_survey).write_bytes(f"{HEADER}\n{AUTHORED}".encode())
    return drafts_survey


def _text(draft):
    return _scope_path(draft).read_bytes().decode("utf-8")


def test_figure_conventions_land_after_the_key_terms_items(scoped):
    _figure_conventions.switch_on(scoped, "survey")
    assert argument_fields(scoped).key_terms == ("twin", "shadow")
    assert "  - too slow -> One\n- figure-conventions: on\n" in _text(scoped)


def test_a_style_line_lands_after_the_key_terms_items(scoped):
    record_style(scoped, "- style: citekeys (3 papers)")
    assert argument_fields(scoped).key_terms == ("twin", "shadow")
    assert "  - too slow -> One\n- style: citekeys (3 papers)\n" in _text(scoped)


@pytest.mark.parametrize(
    "write, line",
    [
        (lambda draft: record_style(draft, "- style: citekeys (3 papers)"), "- style: citekeys"),
        (lambda draft: set_language(draft, "en-GB"), "- language: en-GB"),
    ],
)
def test_an_authored_bullet_below_the_header_is_never_replaced(scoped, write, line):
    write(scoped)
    text = _text(scoped)
    assert text.endswith(AUTHORED)
    assert text.index(line) < text.index("## Covers")


def test_figure_conventions_below_the_header_are_not_the_switch(scoped):
    path = _scope_path(scoped)
    path.write_bytes(path.read_bytes() + b"- figure-conventions: off\n")
    _figure_conventions.switch_on(scoped, "survey")
    text = _text(scoped)
    assert text.endswith("- figure-conventions: off\n")
    assert text.index("- figure-conventions: on") < text.index("## Covers")


@pytest.mark.parametrize(
    "write",
    [
        _draft_fingerprint.stamp,
        lambda draft: record_style(draft, "- style: citekeys (3 papers)"),
        lambda draft: set_language(draft, "en-GB"),
        lambda draft: _figure_conventions.switch_on(draft, "survey"),
    ],
)
def test_a_crlf_scope_keeps_its_line_ends(scoped, write):
    path = _scope_path(scoped)
    path.write_bytes(
        path.read_bytes().replace(b"\n", b"\r\n") + b"- draft digest: `000000000000`\r\n"
    )
    write(scoped)
    raw = path.read_bytes()
    assert raw.count(b"\n") == raw.count(b"\r\n") > 10
