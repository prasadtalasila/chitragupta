import json
import shutil
import subprocess

import pytest

from chitragupta.core import config, programs
from chitragupta.core.draft import style_profile
from chitragupta.core.draft.style_profile import (
    FEATURES,
    REPAIR,
    Block,
    Measures,
    ProfileValeMissing,
    measure,
    paper_blocks,
    run_profile_vale,
    value,
)
from chitragupta.core.draft.style_profile_scan import draft_blocks
from chitragupta.core.refusals import ToolMissing
from tests._ledger_items import add_item, plant_sidecar

vale_only = pytest.mark.skipif(shutil.which("vale") is None, reason="vale not installed")

KEY = "sample_dt_sync_2023"


def rec(label, text):
    return {"label": label, "text": text, "page": 1}


def fake_vale(checks, calls=None):
    def _run(argv, **kwargs):
        if calls is not None:
            calls.append((argv, kwargs))
        findings = [{"Check": c, "Line": line, "Match": "x"} for c, line in checks]
        return subprocess.CompletedProcess(
            argv, 0, stdout=json.dumps({"stdin.md": findings}), stderr=""
        )

    return _run


def test_paper_blocks_cut_references_and_drop_captions(ledger_con):
    add_item(KEY)
    plant_sidecar(
        KEY,
        [
            rec("title", "A Paper"),
            rec("section_header", "1 Introduction"),
            rec("text", "First paragraph."),
            rec("list_item", "an item"),
            rec("formula", "x = 1"),
            rec("table", "| a |"),
            rec("text", "Second paragraph."),
            rec("section_header", "References"),
            rec("text", "Smith 2020."),
        ],
    )
    blocks = paper_blocks(ledger_con, KEY)
    assert [b.kind for b in blocks] == ["heading", "paragraph", "paragraph"]
    assert [b.line for b in blocks] == [1, 2, 3]
    assert blocks[0].text == "1 Introduction"


def test_a_paper_with_a_sidecar_and_no_references_keeps_all(ledger_con):
    add_item(KEY)
    plant_sidecar(KEY, [rec("text", "Only paragraph.")])
    assert [b.text for b in paper_blocks(ledger_con, KEY)] == ["Only paragraph."]


def test_a_paper_without_a_sidecar_is_paragraphs_only(ledger_con):
    add_item(KEY, parsed_text="First one.\n\n\n  \nSecond one\nover two lines.\n")
    blocks = paper_blocks(ledger_con, KEY)
    assert [b.kind for b in blocks] == ["paragraph", "paragraph"]
    assert blocks[1].text == "Second one\nover two lines."


def test_a_paper_with_no_parsed_text_has_no_blocks(ledger_con):
    add_item(KEY)
    assert not paper_blocks(ledger_con, KEY)


def test_an_unknown_or_unparsed_paper_has_no_blocks(ledger_con):
    assert not paper_blocks(ledger_con, "sample_dt_overview_2024")
    ledger_con.execute(
        "INSERT INTO items (citekey, title, status, last_synced)"
        " VALUES ('sample_dt_factory_2022', 'T', 'failed', '2026-01-01')"
    )
    ledger_con.commit()
    assert not paper_blocks(ledger_con, "sample_dt_factory_2022")


def test_markdown_headings_paragraphs_quotes_and_references(tmp_path):
    draft = tmp_path / "d.md"
    draft.write_text(
        "# Intro\nText right after.\nMore text.\n\n> a quote\n> goes on\n\n"
        "## Methods\n\nBody here.\n\n## 2. References\n\nSmith.\n",
        encoding="utf-8",
    )
    assert draft_blocks(draft) == [
        Block("heading", "Intro", 1),
        Block("paragraph", "Text right after.\nMore text.", 2),
        Block("heading", "Methods", 8),
        Block("paragraph", "Body here.", 10),
    ]


def test_markdown_without_a_references_heading_flushes_the_last_block(tmp_path):
    draft = tmp_path / "d.md"
    draft.write_text("Only text.", encoding="utf-8")
    assert draft_blocks(draft) == [Block("paragraph", "Only text.", 1)]


def test_tex_section_titles_are_headings_at_their_lines(tmp_path):
    draft = tmp_path / "d.tex"
    draft.write_text(
        "\\section{Why we measure}\n\nSome text \\cite{k} here.\n\n"
        "\\subsection*{Deeper}\n\\subsubsection[short]{Deepest}\n\nMore.\n\n"
        "\\section{References}\n\nSmith.\n",
        encoding="utf-8",
    )
    blocks = draft_blocks(draft)
    assert [(b.kind, b.text, b.line) for b in blocks] == [
        ("heading", "Why we measure", 1),
        ("paragraph", "Some text          here.", 3),
        ("heading", "Deeper", 5),
        ("heading", "Deepest", 6),
        ("paragraph", "More.", 8),
    ]


def test_vale_missing_raises_the_profile_error(monkeypatch):
    monkeypatch.setattr(programs, "resolve_program", lambda name: None)
    with pytest.raises(ProfileValeMissing) as caught:
        run_profile_vale([Block("paragraph", "Text.", 1)])
    assert isinstance(caught.value, ToolMissing)
    assert isinstance(caught.value, RuntimeError)


def test_vale_is_run_once_on_stdin_with_the_profile_filter(monkeypatch):
    calls = []
    monkeypatch.setattr(programs, "resolve_program", lambda name: "/bin/vale")
    monkeypatch.setattr(style_profile, "_run", fake_vale([("profile.We", 3)], calls))
    blocks = [Block("heading", "Results here", 1), Block("paragraph", "We   ran\nit.", 2)]
    found = run_profile_vale(blocks)
    assert found == [{"Check": "profile.We", "Line": 3, "Match": "x", "block": 1}]
    argv, kwargs = calls[0]
    assert "--ext=.md" in argv
    assert '--filter=.Name startsWith "profile."' in argv
    assert kwargs["input"] == "# Results here\n\nWe ran it."


def test_vale_always_runs_under_the_shipped_config(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(config, "VALE_CONFIG_PATH", tmp_path / "house.ini")
    monkeypatch.setattr(programs, "resolve_program", lambda name: "/bin/vale")
    monkeypatch.setattr(style_profile, "_run", fake_vale([], calls))
    run_profile_vale([Block("paragraph", "Text.", 1)])
    argv, _ = calls[0]
    assert f"--config={config.SHIPPED_VALE_CONFIG_PATH}" in argv
    assert not any("house.ini" in a for a in argv)


def test_vale_failing_without_output_raises(monkeypatch):
    monkeypatch.setattr(programs, "resolve_program", lambda name: "/bin/vale")
    monkeypatch.setattr(
        style_profile,
        "_run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 2, stdout="", stderr="boom"),
    )
    with pytest.raises(ProfileValeMissing, match="boom"):
        run_profile_vale([Block("paragraph", "Text.", 1)])


def test_vale_failing_with_no_stderr_says_so(monkeypatch):
    monkeypatch.setattr(programs, "resolve_program", lambda name: "/bin/vale")
    monkeypatch.setattr(
        style_profile,
        "_run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 2, stdout="", stderr=""),
    )
    with pytest.raises(ProfileValeMissing, match="no stderr output"):
        run_profile_vale([Block("paragraph", "Text.", 1)])


def test_vale_output_that_is_not_json_raises(monkeypatch):
    monkeypatch.setattr(programs, "resolve_program", lambda name: "/bin/vale")
    monkeypatch.setattr(
        style_profile,
        "_run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 0, stdout="not json", stderr=""),
    )
    with pytest.raises(ProfileValeMissing, match="could not read"):
        run_profile_vale([Block("paragraph", "Text.", 1)])


def test_vale_with_empty_stdout_and_exit_zero_is_no_findings(monkeypatch):
    monkeypatch.setattr(programs, "resolve_program", lambda name: "/bin/vale")
    monkeypatch.setattr(
        style_profile,
        "_run",
        lambda argv, **kw: subprocess.CompletedProcess(argv, 0, stdout="", stderr=""),
    )
    assert not run_profile_vale([Block("paragraph", "Text.", 1)])


def patched(monkeypatch, checks):
    monkeypatch.setattr(programs, "resolve_program", lambda name: "/bin/vale")
    monkeypatch.setattr(style_profile, "_run", fake_vale(checks))


def test_measure_with_faked_findings(monkeypatch):
    blocks = [
        Block("heading", "Results of the study", 1),
        Block(
            "paragraph",
            "We ran it. The packet was discarded by the scheduler. We think we know.",
            2,
        ),
        Block("paragraph", "Plain.", 3),
    ]
    patched(
        monkeypatch,
        [
            ("profile.TitleCase", 1),
            ("profile.We", 3),
            ("profile.We", 3),
            ("profile.We", 3),
            ("profile.Passive", 3),
            ("profile.We", 1),
            ("profile.Passive", 1),
        ],
    )
    m = measure(blocks)
    assert m.we_per_paragraph_max == 3
    assert m.we_by_block == {1: 3, 2: 0}
    assert m.passive_share == 0.25
    assert m.longest_sentence_words == 7
    assert m.avg_sentence_words == 3.8
    assert m.heading_case == "sentence"
    assert m.case_by_block == {0: "sentence"}


def test_heading_cases_one_word_both_and_neither(monkeypatch):
    blocks = [
        Block("heading", "Intro", 1),
        Block("heading", "Results Of The Study", 2),
        Block("heading", "Plain Words", 3),
        Block("heading", "Results of the study", 4),
        Block("heading", "More Results Here", 5),
        Block("paragraph", "Text.", 6),
    ]
    patched(
        monkeypatch,
        [
            ("profile.SentenceCase", 3),
            ("profile.TitleCase", 3),
            ("profile.TitleCase", 7),
            ("profile.SentenceCase", 9),
            ("profile.Other", 11),
        ],
    )
    m = measure(blocks)
    assert m.case_by_block == {1: "neither", 2: "both", 3: "sentence", 4: "title"}
    assert m.heading_case is None


def test_a_majority_of_title_headings_gives_title(monkeypatch):
    blocks = [
        Block("heading", "Two Words", 1),
        Block("heading", "More Words", 2),
        Block("heading", "Mixed case here", 3),
        Block("paragraph", "Text.", 4),
    ]
    patched(
        monkeypatch,
        [("profile.SentenceCase", 1), ("profile.SentenceCase", 3), ("profile.TitleCase", 5)],
    )
    assert measure(blocks).heading_case == "title"


def test_a_tie_in_heading_case_gives_no_value(monkeypatch):
    blocks = [
        Block("heading", "Two Words", 1),
        Block("heading", "Two words", 2),
        Block("paragraph", "Text.", 3),
    ]
    patched(monkeypatch, [("profile.SentenceCase", 1), ("profile.TitleCase", 3)])
    assert measure(blocks).heading_case is None


def test_measure_of_nothing_is_all_none(monkeypatch):
    monkeypatch.setattr(programs, "resolve_program", lambda name: None)
    expected = Measures(None, None, None, None, None, {}, {})
    assert measure([]) == expected
    assert measure([Block("heading", "Only A Heading", 1)]) == expected
    assert measure([Block("paragraph", "...", 1)]) == expected


def test_value_reads_each_feature_and_refuses_unknown():
    m = Measures(12.5, 0.1, 30, 2, "title", {}, {})
    assert [value(m, f) for f in FEATURES] == [12.5, 0.1, 30, 2, "title"]
    assert set(REPAIR) == set(FEATURES)
    with pytest.raises(ValueError, match="unknown style feature"):
        value(m, "nope")


@vale_only
def test_measure_counts_the_worked_example():
    blocks = [
        Block("heading", "Results of the study", 1),
        Block(
            "paragraph",
            "We ran it. The packet was discarded by the scheduler. We think we know.",
            2,
        ),
    ]
    m = measure(blocks)
    assert m.we_per_paragraph_max == 3
    assert m.passive_share == 0.33
    assert m.heading_case == "sentence"
    assert m.longest_sentence_words == 7


@vale_only
def test_a_title_case_heading_is_title_under_real_vale():
    blocks = [Block("heading", "Results Of The Study", 1), Block("paragraph", "Text here.", 2)]
    assert measure(blocks).case_by_block == {0: "neither"}


def test_a_commented_tex_section_is_not_a_heading(tmp_path):
    draft = tmp_path / "d.tex"
    draft.write_text(
        "% \\section{Old Title}\n  % \\section{Another Old}\nReal text.\n", encoding="utf-8"
    )
    assert [(b.kind, b.text) for b in draft_blocks(draft)] == [("paragraph", "Real text.")]


def test_a_tex_title_with_nested_braces_keeps_the_inner_words(tmp_path):
    draft = tmp_path / "d.tex"
    draft.write_text("\\section{The \\emph{x} case}\n\nBody.\n", encoding="utf-8")
    assert draft_blocks(draft)[0] == Block("heading", "The x case", 1)


def test_an_unclosed_tex_title_is_not_a_heading(tmp_path):
    draft = tmp_path / "d.tex"
    draft.write_text("\\section{Never closed\n", encoding="utf-8")
    assert not [b for b in draft_blocks(draft) if b.kind == "heading"]


def test_a_markdown_heading_needs_a_space_after_the_hashes(tmp_path):
    draft = tmp_path / "d.md"
    draft.write_text("#hashtag\n\n####### seven\n\n###### Six deep\n\n#\ttab\n", encoding="utf-8")
    assert [(b.kind, b.text) for b in draft_blocks(draft)] == [
        ("paragraph", "#hashtag"),
        ("paragraph", "####### seven"),
        ("heading", "Six deep"),
        ("paragraph", "#\ttab"),
    ]


def test_fenced_code_is_neither_heading_nor_paragraph(tmp_path):
    draft = tmp_path / "d.md"
    draft.write_text(
        "Before.\n```python\n# comment, not a heading\nwe we we\n~~~\n```\nAfter.\n\n"
        "~~~\n# also code\n```\n~~~\n\n# Real\n",
        encoding="utf-8",
    )
    assert [(b.kind, b.text, b.line) for b in draft_blocks(draft)] == [
        ("paragraph", "Before.", 1),
        ("paragraph", "After.", 7),
        ("heading", "Real", 14),
    ]
