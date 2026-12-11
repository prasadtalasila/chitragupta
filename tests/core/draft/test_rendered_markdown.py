from chitragupta.core import config
from chitragupta.core.draft.rendered_markdown import with_math

MAPPING = """\
| ASCII in the draft | LaTeX |
| --- | --- |
| `k = 4` | `k = 4` |
| `tau` | `\\tau` |
| `dW/dt = -W/tau` | `\\frac{dW}{dt} = -\\frac{W}{\\tau}` |
"""


def _draft(mapping=MAPPING):
    draft = config.DRAFTS_DIR / "dt" / "tank.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text("# Tank\n", encoding="utf-8")
    if mapping is not None:
        dossier = config.DOSSIERS_DIR / "dt" / "tank"
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / "math.md").write_text(mapping, encoding="utf-8")
    return draft


def test_a_mapped_span_becomes_dollar_math(isolated_config):
    assert with_math(_draft(), "set `k = 4` now") == "set $k = 4$ now"


def test_a_marked_block_becomes_display_math(isolated_config):
    text = "<!-- math -->\n```\ndW/dt = -W/tau\n```\n"
    assert with_math(_draft(), text) == "$$\n\\frac{dW}{dt} = -\\frac{W}{\\tau}\n$$\n"


def test_an_unmapped_span_and_a_fence_stay(isolated_config):
    text = "the field `as_of` stays\n\n```\ntau\n```\n"
    assert with_math(_draft(), text) == text


def test_a_draft_with_no_math_md_returns_the_text_unchanged(isolated_config):
    assert with_math(_draft(None), "set `k = 4` now") == "set `k = 4` now"
