import pytest

from chitragupta.core.draft import style_paragraphs
from tests.core.draft.test_style_argument import with_genre, write

A = (
    "Most twins in the survey were prototypes that gave observability to the operator "
    "[@smith_simply_2020]."
)
B = (
    "The survey found that most twins were prototypes giving the operator observability, "
    "not control [@smith_simply_2020]."
)
OTHER = (
    "Calibration of the pump model needs four readings taken a day apart by hand "
    "[@smith_simply_2020]."
)


def draft_of(*blocks, heading="## Results"):
    return "\n\n".join([heading, *blocks]) + "\n"


def tex(text):
    return text.replace("[@smith_simply_2020]", "\\citep{smith_simply_2020}")


def pairs(tmp_path, text, name="d.md"):
    return style_paragraphs.pairs(write(tmp_path, text, name))


class TestPairs:
    def test_a_repeat_in_one_section_is_one_pair(self, tmp_path):
        [pair] = pairs(tmp_path, draft_of(A, OTHER, B))
        assert (pair.first.text, pair.repeat.text) == (A, B)
        assert pair.first.keys == ("smith_simply_2020",)

    def test_a_different_fact_from_one_source_is_none(self, tmp_path):
        assert not pairs(tmp_path, draft_of(A, OTHER))

    def test_the_same_words_with_another_key_are_none(self, tmp_path):
        other = B.replace("smith_simply_2020", "jones_novel_2021")
        assert not pairs(tmp_path, draft_of(A, other))

    def test_a_repeat_across_level_two_sections_is_none(self, tmp_path):
        assert not pairs(tmp_path, draft_of(A, "## Next", B))
        assert not pairs(tmp_path, tex(draft_of(A, "\\section{Next}", B, heading="")), "d.tex")

    def test_a_subsection_belongs_to_its_section(self, tmp_path):
        assert len(pairs(tmp_path, draft_of(A, "### Detail", B))) == 1
        text = tex(draft_of(A, "\\subsection{Detail}", B, heading="\\section{Results}"))
        assert len(pairs(tmp_path, text, "d.tex")) == 1

    def test_a_repeat_inside_one_paragraph_is_none(self, tmp_path):
        assert not pairs(tmp_path, draft_of(f"{A} {B}"))

    def test_three_paragraphs_give_three_pairs(self, tmp_path):
        assert len(pairs(tmp_path, draft_of(A, B, f"Again, {A}"))) == 3

    def test_two_repeats_between_two_paragraphs_are_one_pair(self, tmp_path):
        [pair] = pairs(tmp_path, draft_of(f"{A} {OTHER}", f"{B} {OTHER}"))
        assert pair.first.text == pair.repeat.text == OTHER

    def test_a_short_paragraph_is_not_compared(self, tmp_path):
        short = "Most twins were prototypes [@smith_simply_2020]."
        assert not pairs(tmp_path, draft_of(short, short))

    @pytest.mark.parametrize(
        "block",
        [
            f"- {B}",
            f"1. {B}",
            f"| {B} |",
            f"Table: {B}",
            f"![{B}](figure.png)",
            f"> {B}",
            f"```text\n{B}\n```",
            f"$$\n{B}\n$$",
            f"## References\n\n{B}",
        ],
    )
    def test_skipped_blocks(self, tmp_path, block):
        assert not pairs(tmp_path, draft_of(A, block))

    def test_a_latex_table_is_not_prose(self, tmp_path):
        table = f"\\begin{{table}}\n\n{B}\n\n\\end{{table}}"
        assert not pairs(tmp_path, tex(draft_of(A, table, heading="\\section{R}")), "d.tex")

    def test_the_document_environment_is_prose(self, tmp_path):
        body = draft_of("\\begin{document}", A, B, "\\end{document}", heading="\\section{R}")
        assert len(pairs(tmp_path, tex(body), "d.tex")) == 1

    def test_prose_after_an_environment_is_read(self, tmp_path):
        table = "\\begin{table}\nx\n\\end{table}"
        body = draft_of(table, A, B, heading="\\section{R}")
        assert len(pairs(tmp_path, tex(body), "d.tex")) == 1

    def test_an_empty_draft_has_none(self, tmp_path):
        assert not pairs(tmp_path, "")


class TestFindings:
    def test_the_finding(self, tmp_path):
        [found] = style_paragraphs.findings(write(tmp_path, draft_of(A, B)))
        assert found["rule"] == "chitragupta.LaboredPoint"
        assert found["match"] == "Most twins in the survey were"
        assert (found["line"], found["repair"]) == (3, "review")
        assert found["places"] == [{"line": 3, "text": A}, {"line": 5, "text": B}]
        assert "WRITING-STANDARDS.md §4" in found["message"]
        assert found["message"].endswith("For the author to decide; do not edit for this unasked.")
        assert found["suggestions"] == [
            {
                "source": "rule",
                "kind": "trim",
                "text": "Trim the repeat at line 5.",
                "line": 5,
                "keep_citations": [],
                "new_words": ["found", "giving", "control"],
            }
        ]

    def test_a_citation_only_the_repeat_holds_is_one_to_keep(self, tmp_path):
        both = B.replace("2020]", "2020; @jones_novel_2021]")
        [found] = style_paragraphs.findings(write(tmp_path, draft_of(A, both)))
        assert found["suggestions"][0]["keep_citations"] == ["jones_novel_2021"]

    def test_a_citation_the_paragraph_holds_elsewhere_is_not(self, tmp_path):
        both = B.replace("2020]", "2020; @jones_novel_2021]")
        rest = "The pump was left alone [@jones_novel_2021]."
        [found] = style_paragraphs.findings(write(tmp_path, draft_of(A, f"{both} {rest}")))
        assert found["suggestions"][0]["keep_citations"] == []

    def test_places_name_each_sentences_own_line(self, tmp_path):
        wrapped = (
            "A sentence of the later paragraph\nthat says nothing.\nThe survey found that most\n"
            "twins were prototypes giving the operator observability [@smith_simply_2020]."
        )
        text = tex(draft_of(A, wrapped, heading="\\section{R}"))
        [found] = style_paragraphs.findings(write(tmp_path, text, "d.tex"))
        assert [place["line"] for place in found["places"]] == [3, 7]
        assert "\n" not in found["places"][1]["text"]

    def test_a_digest_is_exempt(self, isolated_config):
        draft = with_genre(isolated_config, "digest", draft_of(A, B))
        assert len(style_paragraphs.pairs(draft)) == 1
        assert style_paragraphs.findings(draft) == []

    def test_a_survey_is_not(self, isolated_config):
        assert style_paragraphs.findings(with_genre(isolated_config, "survey", draft_of(A, B)))
