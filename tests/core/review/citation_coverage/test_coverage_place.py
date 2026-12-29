import re
from pathlib import Path

from chitragupta.core.draft.dossier._outline import parse
from chitragupta.core.review.citation_coverage._place import (
    APPARATUS,
    RATIO,
    Heading,
    Placement,
    draft_headings,
    place_queries,
)

DRAFT = """# Digital Twins in Operation

## Keeping the twin true

Push-on-change synchronisation with a staleness budget holds worst-case
staleness under two seconds.

### Staleness budgets

A budget names how old the state may be before it is marked stale.

## Using the state stream

Anomaly detection over the state stream flags drift in constant memory.

## Integrating with everything else

An asset model registry is a contract between teams.

## References
"""

KEEP = Heading("Keeping the twin true", 3)
STREAM = Heading("Using the state stream", 12)
INTEGRATE = Heading("Integrating with everything else", 16)


def _place(queries, **kw):
    kw.setdefault("genre", "survey")
    kw.setdefault("outline", None)
    kw.setdefault("logged", {})
    return place_queries(DRAFT, queries, **kw)


def test_headings_skip_the_title_and_references():
    assert [heading for heading, _ in draft_headings(DRAFT, "survey")] == [KEEP, STREAM, INTEGRATE]


def test_a_section_text_runs_to_the_next_level_two_heading():
    texts = dict(draft_headings(DRAFT, "survey"))
    assert "Staleness budgets" in texts[KEEP]
    assert "Anomaly" not in texts[KEEP]


def test_latex_sections_are_headings_too():
    tex = (
        "\\section{Keeping the twin true}\nstaleness budget\n"
        "\\section*{Using the state stream}\nanomaly\n"
    )
    assert [h.title for h, _ in draft_headings(tex, "thesis-chapter")] == [
        "Keeping the twin true",
        "Using the state stream",
    ]


def test_a_logged_section_wins():
    placed = _place(["anomaly detection"], logged={"anomaly detection": "Keeping the twin true"})
    assert placed["anomaly detection"] == Placement(KEEP, "exact")


def test_a_logged_section_that_no_longer_exists_falls_through():
    placed = _place(
        ["anomaly detection state stream"], logged={"anomaly detection state stream": "Gone"}
    )
    assert placed["anomaly detection state stream"] == Placement(STREAM, "text")


def test_an_outline_query_goes_to_its_section():
    outline = parse(
        "# Outline\n## Integrating with everything else\nqueries:\n- staleness budget\n"
    )
    assert _place(["staleness budget"], outline=outline)["staleness budget"] == Placement(
        INTEGRATE, "outline"
    )


def test_an_outline_section_missing_from_the_draft_falls_through():
    outline = parse("# Outline\n## Old heading\nqueries:\n- anomaly detection state stream\n")
    placed = _place(["anomaly detection state stream"], outline=outline)
    assert placed["anomaly detection state stream"] == Placement(STREAM, "text")


def test_a_query_equal_to_a_heading_goes_there():
    assert _place(["  using THE state   stream "])["  using THE state   stream "] == Placement(
        STREAM, "heading"
    )


def test_text_match_uses_subsection_words():
    assert _place(["budget marked stale"])["budget marked stale"] == Placement(KEEP, "text")


def test_a_query_matching_nothing_goes_to_the_whole_draft():
    assert _place(["sourdough hydration"])["sourdough hydration"] == Placement(None, "none")


def test_a_close_second_sends_the_query_to_the_whole_draft():
    text = "## Alpha\n\ntwin twin registry\n\n## Beta\n\ntwin twin registry\n"
    placed = place_queries(text, ["twin registry"], genre="survey", outline=None, logged={})
    assert placed["twin registry"] == Placement(None, "none")
    assert RATIO == 1.2


def test_two_headings_with_the_same_title_keep_their_own_lines():
    text = "## Methods\n\nkalman filter\n\n## Methods\n\nco-simulation\n"
    placed = place_queries(text, ["co-simulation"], genre="survey", outline=None, logged={})
    assert placed["co-simulation"] == Placement(Heading("Methods", 5), "text")


def test_a_title_equal_to_two_headings_goes_to_the_whole_draft():
    text = "## Methods\n\nkalman\n\n## Methods\n\nkalman\n"
    placed = place_queries(text, ["methods"], genre="survey", outline=None, logged={})
    assert placed["methods"] == Placement(None, "none")


def test_deep_research_apparatus_is_never_a_target():
    text = (
        "## Summary\n\nanomaly anomaly\n\n## Synthesis Briefing\n\nanomaly\n\n"
        "## Body\n\nanomaly once\n"
    )
    placed = place_queries(text, ["anomaly"], genre="deep-research", outline=None, logged={})
    assert placed["anomaly"] == Placement(Heading("Body", 9), "text")


def _fold(title):
    return re.sub(r"[^a-z0-9]+", " ", title.casefold()).strip()


def test_apparatus_names_every_heading_of_the_deep_research_template():
    skill = Path(".claude/skills/deep-research/references/report.md").read_text(encoding="utf-8")
    template = skill.split("## 5. Final report template")[1].split("## 6. ")[0]
    headings = [line[3:].strip() for line in template.splitlines() if line.startswith("## ")]
    named = {h for h in headings if not h.startswith("<")}
    assert named and {_fold(h) for h in named} <= {_fold(h) for h in APPARATUS["deep-research"]}


def test_a_draft_without_sections_places_everything_on_the_whole_draft():
    placed = place_queries("Just prose.\n", ["anomaly"], genre=None, outline=None, logged={})
    assert placed["anomaly"] == Placement(None, "none")


def test_a_numbered_heading_matches_its_unnumbered_query():
    text = "## 3. Concepts that constrain the architecture\n\nx\n\n## 3.2 Gap analysis\n\ny\n"
    placed = place_queries(
        text,
        ["Concepts that constrain the architecture", "Gap analysis"],
        genre="survey",
        outline=None,
        logged={},
    )
    assert placed["Gap analysis"] == Placement(Heading("3.2 Gap analysis", 5), "heading")
    assert placed["Concepts that constrain the architecture"].method == "heading"


FENCED = """## Install

```sh
## install the tools
pip install chitragupta
```

~~~
## not a heading either
~~~

## Use

Run it.
"""


def test_a_hash_line_in_a_code_fence_is_not_a_heading():
    found = draft_headings(FENCED, "tutorial")
    assert [h.title for h, _ in found] == ["Install", "Use"]
    assert "install the tools" in dict(found)[Heading("Install", 1)]


def test_a_latex_draft_is_read_with_latex_rules():
    tex = "\\section{Install}\nUse `tick and\n\\section{Use}\nthen` x.\n"
    assert [h.title for h, _ in draft_headings(tex, "tutorial", latex=True)] == ["Install", "Use"]
    assert [h.title for h, _ in draft_headings(tex, "tutorial")] == ["Install"]


def test_inline_code_in_a_heading_stays_in_its_title():
    md = "## The `--section` flag\n\ntext\n"
    tex = "\\section{Using \\verb|x|}\ntext\n"
    assert [h.title for h, _ in draft_headings(md, "tutorial")] == ["The `--section` flag"]
    assert [h.title for h, _ in draft_headings(tex, "tutorial", latex=True)] == ["Using \\verb|x|"]
