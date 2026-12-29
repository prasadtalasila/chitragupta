import re

import pytest

from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.style import edits as style_edits, occurrences as style_occurrences


def fixed(text, match, replacement, line=1, nth=0):
    lines = text.split("\n")
    start = -1
    for _ in range(nth + 1):
        start = lines[line - 1].find(match, start + 1)
    edit = style_edits.edit_for(lines, line, start + 1, start + len(match), match, replacement)
    return style_edits.applied(text, [edit])


class TestEditFor:
    def test_a_replacement_takes_the_matched_words_place(self):
        text = "The set is comprised of parts.\n"
        assert fixed(text, "is comprised of", "comprises") == "The set comprises parts.\n"

    @pytest.mark.parametrize(
        "text, match, replacement, expected",
        [
            pytest.param(
                "Utilize X here.",
                "Utilize",
                "use",
                "Use X here.",
                id="a replacement keeps the matchs initial capital",
            ),
            pytest.param(
                "This is obviously true.",
                "obviously",
                None,
                "This is true.",
                id="a removal eats one adjacent space",
            ),
            pytest.param(
                "Obviously the sky.",
                "Obviously",
                None,
                "The sky.",
                id="a removal that began a sentence capitalises the next word",
            ),
            pytest.param(
                "Then, Obviously the sky.",
                "Obviously",
                None,
                "Then, the sky.",
                id="a removal after a comma does not capitalise",
            ),
            pytest.param(
                "Obviously \tthe sky.",
                "Obviously",
                None,
                "\tThe sky.",
                id="a removal skips spaces and tabs to the next word",
            ),
            pytest.param(
                "It is true obviously\nnext",
                "obviously",
                None,
                "It is true\nnext",
                id="a removal at the end of a line eats the space before it",
            ),
            pytest.param(
                "Obviously\nthe sky.",
                "Obviously",
                None,
                "\nthe sky.",
                id="the next word on another line is left alone",
            ),
        ],
    )
    def test_a_word_is_removed_or_replaced_in_place(self, text, match, replacement, expected):
        assert fixed(text, match, replacement) == expected

    def test_a_removal_after_a_full_stop_capitalises_the_next_word(self):
        text = "It rains. Obviously the sky is grey."
        assert fixed(text, "Obviously", None) == "It rains. The sky is grey."

    @pytest.mark.parametrize("heading", ["## 1. Introduction", "\\section{Introduction}"])
    def test_a_removal_after_a_heading_line_capitalises_the_next_word(self, heading):
        text = f"{heading}\n\nObviously the twin.\n"
        assert fixed(text, "Obviously", None, line=3) == f"{heading}\n\nThe twin.\n"

    def test_a_removal_later_on_a_heading_line_does_not_capitalise(self):
        text = "## Using Really large models\n"
        assert fixed(text, "Really", None) == "## Using large models\n"

    def test_a_removal_after_a_word_on_the_line_before_does_not(self):
        text = "It is plain\nObviously the twin.\n"
        assert fixed(text, "Obviously", None, line=2) == "It is plain\nthe twin.\n"

    def test_it_works_on_a_later_line_with_columns_in_code_points(self):
        text = "First.\n\n😀 This is obviously true.\n"
        assert fixed(text, "obviously", None, line=3) == "First.\n\n😀 This is true.\n"

    def test_the_labels_name_the_choice(self):
        lines = ["We utilize it."]
        assert (
            style_edits.edit_for(lines, 1, 4, 10, "utilize", "use")["label"] == "Replace with “use”"
        )
        assert style_edits.edit_for(lines, 1, 4, 10, "utilize", None)["label"] == "Delete “utilize”"

    def test_edits_on_one_line_are_made_last_first(self):
        lines = ["Obviously it is obviously so."]
        edits = [
            style_edits.edit_for(lines, 1, 1, 9, "Obviously", None),
            style_edits.edit_for(lines, 1, 17, 25, "obviously", None),
        ]
        assert style_edits.applied(lines[0], edits) == "It is so."


class TestCitationOverlap:
    @pytest.mark.parametrize(
        "text, match",
        [
            ("As shown \\citep{sample_dt_overview_2024} here.", "citep"),
            ("As shown [@sample_dt_overview_2024] here.", "@sample_dt_overview_2024"),
            ("As shown [see @sample_dt_overview_2024, p. 3] here.", "see"),
            ("As shown @sample_dt_overview_2024 here.", "@sample_dt_overview_2024"),
        ],
    )
    def test_an_edit_inside_a_citation_overlaps_it(self, text, match):
        start = text.find(match)
        assert style_edits.overlaps(style_edits.citation_spans(text), start, start + len(match))

    def test_an_edit_beside_a_citation_does_not(self):
        text = "Plainly \\citep{sample_dt_overview_2024} here."
        assert not style_edits.overlaps(style_edits.citation_spans(text), 0, 8)


OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"

COMMAND_SHAPES = [
    f"As \\citep[{{[p.~3]}}]{{{OVERVIEW}}} said.",
    f"As \\citep[see also \\citealt{{{SYNC}}}]{{{OVERVIEW}}} said.",
    f"As \\citep[{{see]{{{SYNC}}}}}]{{{OVERVIEW}}} said.",
    f"As \\citep {OVERVIEW} said.",
    f"As \\cite(see){{{OVERVIEW}}} said.",
    f"As \\cites{{{OVERVIEW}}}[a][b][c]{{{SYNC}}} said.",
    f"As \\cites(pre)(post)[a][b]{{{OVERVIEW}}}[c][d]{{{SYNC}}} said.",
    f"As \\cite{{\u00a0{OVERVIEW}}} said.",
    f"As \\citeauthor (see \\cite{{{SYNC}}}) said.",
    f"As \\cite [{{]}}]\n{{{OVERVIEW}}} said.",
]


def _keys(text):
    return [text[p.start : p.end] for p in citation_gate.citation_places(text, latex=True)]


class TestEveryCommandShapeKeepsItsKeys:
    @pytest.mark.parametrize("text", COMMAND_SHAPES)
    def test_every_key_the_gate_reads_lies_inside_a_citation_span(self, text):
        spans = style_edits.citation_spans(text)
        places = citation_gate.citation_places(text, latex=True)
        assert places
        assert all(any(low <= p.start and p.end <= high for low, high in spans) for p in places)

    @pytest.mark.parametrize("text", COMMAND_SHAPES)
    @pytest.mark.parametrize("replacement", ["X", None])
    def test_no_style_fix_offered_on_a_command_changes_a_key_byte(self, text, replacement):
        lines = text.split("\n")
        findings = []
        for row, line in enumerate(lines, 1):
            for word in re.finditer(r"[^\s\\{}\[\]()]+", line):
                action = {"Name": "replace", "Params": [replacement]} if replacement else None
                findings.append(
                    {
                        "Check": "chitragupta.Test",
                        "Match": word.group(),
                        "Line": row,
                        "Span": [word.start() + 1, word.end()],
                        "Message": "m",
                        "Severity": "warning",
                        "Action": action or {"Name": "remove", "Params": None},
                    }
                )
        edits = [
            edit
            for found in style_occurrences.group(findings, text)
            for occurrence in found["occurrences"]
            for edit in occurrence.get("fix", {}).get("edits", [])
        ]
        for edit in edits:
            assert _keys(style_edits.applied(text, [edit])) == _keys(text)
