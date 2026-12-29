import json

import pytest

from chitragupta.core.corpus import ledger
from chitragupta.core import reference_entries, references_ieee
from chitragupta.core.journal import _steps
from chitragupta.core.draft import references_section
from chitragupta.core.draft import references, references_renumber
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused

from tests.conftest import content_draft, make_reference
from tests.kits.draft import SAMPLE_SURVEY
from tests.ledger_faults import damage_past_the_header


class TestUsedCitekeys:
    def test_dedupes_and_keeps_first_appearance_order(self):
        text = "[@zebra2024] and \\citep{apple2024} and [@zebra2024] again"
        assert references.used_citekeys(text) == ["zebra2024", "apple2024"]

    def test_no_citations(self):
        assert references.used_citekeys("just prose") == []

    def test_a_commented_out_latex_citation_is_not_used(self):
        text = "\\citep{zebra2024}\n% Dropped: \\citep{apple2024}\n"
        assert references.used_citekeys(text, latex=True) == ["zebra2024"]
        assert references.used_citekeys("30% [@apple2024]") == ["apple2024"]

    def test_ignores_a_citekey_inside_a_code_span(self):
        assert references.used_citekeys("[1] A Paper, 2024. `ghost2024`") == []


class TestHasSection:
    @pytest.mark.parametrize(
        "heading",
        [
            "## References",
            "# References",
            "###### References",
            "## 6. References",
            "## 6) References",
            "## references",
        ],
    )
    def test_matches_various_heading_styles(self, heading):
        assert references_section.has_section(f"Some text\n\n{heading}\n\nmore\n")

    def test_no_match_for_unrelated_heading(self):
        assert not references_section.has_section("## Introduction\n\nSome text.\n")

    def test_no_match_for_references_mentioned_in_prose(self):
        assert not references_section.has_section("See the references cited above.\n")

    def test_no_match_for_a_heading_inside_a_code_fence(self):
        draft = "# Lesson\n\n```markdown\n## References\n- an example\n```\n\nMore lesson.\n"
        assert not references_section.has_section(draft)

    def test_finds_a_real_heading_after_a_code_fence(self):
        draft = "# Lesson\n\n```markdown\n## References\n```\n\n## References\n\n[1] X. `k`\n"
        lines = draft.splitlines(keepends=True)
        assert lines[references_section.section_start(lines)].strip() == "## References"

    def test_no_match_for_a_bibliography_heading_inside_a_code_fence(self):
        draft = "# Lesson\n\n```markdown\n## Bibliography\n- an example\n```\n\nMore lesson.\n"
        assert not references_section.has_section(draft)

    def test_a_title_does_not_run_onto_the_next_line(self):
        assert not references_section.has_section("# D\n\n## 6.\nReferences\n")

    @pytest.mark.parametrize(
        "heading",
        [
            "## References",
            "# References",
            "###### References",
            "## 6. References",
            "## 6) References",
            "## 1.14 References",
            "### 12.14 References",
            "## 1.2.3.4 References",
            "## Bibliography",
            "## Works cited",
            "## Works Cited",
            "## 7. Bibliography",
            "## A. References",
            "## IV. Works cited",
        ],
    )
    def test_matches_bare_and_numbered_headings(self, heading):
        assert references_section.has_section(f"# Draft\n\n{heading}\n\n[1] X. `k`\n")

    @pytest.mark.parametrize(
        "heading",
        [
            "## Introduction",
            "## 3.5 The published reference architectures",
            "## Further References",
            "## References and notes",
            "## Reference",
            "## Bibliographic notes",
            "## Further reading",
            "## See. References",
            "####### References",
        ],
    )
    def test_does_not_match_a_heading_that_is_not_the_bibliography(self, heading):
        assert not references_section.has_section(f"# Draft\n\n{heading}\n\nProse.\n")


class TestSectionEnd:
    def test_runs_to_the_next_heading_of_any_level(self):
        draft = "## References\n\n[1] X. `k`\n\n## Appendix\n\nmore\n"
        lines = draft.splitlines(keepends=True)
        start = references_section.section_start(lines)
        end = references_section.section_end(lines, start)
        assert lines[start:end] == ["## References\n", "\n", "[1] X. `k`\n", "\n"]
        assert lines[end] == "## Appendix\n"

    def test_a_deeper_heading_still_ends_the_section(self):
        draft = "## References\n\n[1] X. `k`\n\n### Acknowledgments\n\nthanks\n"
        lines = draft.splitlines(keepends=True)
        start = references_section.section_start(lines)
        end = references_section.section_end(lines, start)
        assert lines[end] == "### Acknowledgments\n"

    def test_runs_to_end_of_file_when_nothing_follows(self):
        draft = "## References\n\n[1] X. `k`\n"
        lines = draft.splitlines(keepends=True)
        start = references_section.section_start(lines)
        end = references_section.section_end(lines, start)
        assert end == len(lines)

    def test_a_heading_inside_a_code_fence_does_not_end_the_section(self):
        draft = "## References\n\n[1] X. `k`\n\n```markdown\n## Appendix\n```\n\nstill references\n"
        lines = draft.splitlines(keepends=True)
        start = references_section.section_start(lines)
        end = references_section.section_end(lines, start)
        assert end == len(lines)

    @pytest.mark.parametrize("underline", ["=====", "---", "==  "])
    def test_a_setext_heading_ends_the_section(self, underline):
        draft = f"## References\n\n[1] old\n\nAppendix A: Proofs\n{underline}\n\nKept.\n"
        lines = draft.splitlines(keepends=True)
        end = references_section.section_end(lines, references_section.section_start(lines))
        assert lines[end] == "Appendix A: Proofs\n"

    @pytest.mark.parametrize(
        "tail",
        [
            "\n---\n\nstill references\n",
            "[2] next\n---\n",
            "\nNot a heading\n   ---\n",
            "\n```\nFenced\n---\n```\n",
        ],
    )
    def test_a_line_pandoc_does_not_read_as_a_setext_heading_does_not_end_it(self, tail):
        draft = f"## References\n\n[1] old\n{tail}"
        lines = draft.splitlines(keepends=True)
        end = references_section.section_end(lines, references_section.section_start(lines))
        assert end == len(lines)

    @pytest.mark.parametrize("underline", ["==========", "---"])
    def test_a_setext_references_heading_is_found(self, underline):
        draft = f"# D\n\nProse.\n\nReferences\n{underline}\n\n[1] old\n\nAppendix\n===\n\nKept.\n"
        lines = draft.splitlines(keepends=True)
        start = references_section.section_start(lines)
        end = references_section.section_end(lines, start)
        assert (lines[start], lines[end]) == ("References\n", "Appendix\n")

    def test_a_setext_references_title_needs_its_blank_line_before(self):
        assert not references_section.has_section("# D\n\nProse.\nReferences\n===\n")


class TestFormatEntry:
    def test_article_is_quoted_inside_an_italic_journal(self):
        entry = references_ieee.format_entry(
            "k",
            "A Study",
            "2024",
            {"author": "Doe, Jane", "journal": "J. Things", "volume": "2", "pages": "1--9"},
        )
        assert entry == 'J. Doe, "A Study," *J. Things*, vol. 2, pp. 1–9, 2024.'

    def test_work_with_no_container_is_italic_and_unquoted(self):
        entry = references_ieee.format_entry(
            "k", "A Whole Book", "2020", {"author": "Doe, Jane", "publisher": "MIT Press"}
        )
        assert entry == "J. Doe, *A Whole Book*, MIT Press, 2020."

    def test_proceedings_paper_gets_in_prefix(self):
        entry = references_ieee.format_entry(
            "k", "A Paper", "2021", {"author": "Doe, Jane", "booktitle": "Proc. Conf."}
        )
        assert "in *Proc. Conf.*" in entry

    @pytest.mark.parametrize(
        "author,expected",
        [
            ("Doe, Jane", "J. Doe"),
            ("Jane Doe", "J. Doe"),
            ("Doe, Jane Mary", "J. M. Doe"),
            ("Smith, Jean-Paul", "J.-P. Smith"),
            ("A, X and B, Y", "X. A and Y. B"),
            ("A, X and B, Y and C, Z", "X. A, Y. B, and Z. C"),
            ("{IEEE Standards Association}", "IEEE Standards Association"),
        ],
    )
    def test_author_lists(self, author, expected):
        assert references_ieee.format_entry(
            "k", "T", "2024", {"author": author, "journal": "J"}
        ).startswith(expected + ",")

    def test_more_than_six_authors_collapses_to_et_al(self):
        author = " and ".join(f"Last{i}, First{i}" for i in range(7))
        entry = references_ieee.format_entry("k", "T", "2024", {"author": author, "journal": "J"})
        assert entry.startswith("F. Last0 et al.,")

    def test_bibtex_and_others_truncation_renders_as_et_al(self):
        entry = references_ieee.format_entry(
            "k", "T", "2024", {"author": "Doe, Jane and others", "journal": "J"}
        )
        assert entry.startswith("J. Doe et al.,")

    def test_author_separator_split_across_a_wrapped_line(self):
        entry = references_ieee.format_entry(
            "k", "T", "2024", {"author": "Smith, Jane\n  and Doe, John", "journal": "J"}
        )
        assert entry.startswith("J. Smith and J. Doe,")

    def test_page_range_with_a_single_hyphen_gets_an_en_dash(self):
        entry = references_ieee.format_entry("k", "T", "2024", {"journal": "J", "pages": "1-10"})
        assert "pp. 1–10," in entry

    def test_title_ending_in_an_abbreviation_keeps_its_period(self):
        entry = references_ieee.format_entry("k", "A Report on the U.S.", "2024", {})
        assert "*A Report on the U.S.*" in entry

    def test_title_ending_in_an_ordinary_period_has_it_stripped(self):
        entry = references_ieee.format_entry("k", "A Study.", "2024", {})
        assert "*A Study*" in entry

    def test_booktitle_wins_over_journal_for_a_dual_field_entry(self):
        entry = references_ieee.format_entry(
            "k", "A Chapter", "2024", {"journal": "J. Stray", "booktitle": "Proc. Conf."}
        )
        assert "in *Proc. Conf.*" in entry
        assert "J. Stray" not in entry

    def test_editor_is_used_when_there_is_no_author(self):
        entry = references_ieee.format_entry(
            "k", "A Volume", "2015", {"editor": "Ed, One", "publisher": "Springer"}
        )
        assert entry.startswith("O. Ed, Eds.,")

    def test_single_page_uses_p_not_pp(self):
        assert "p. 7," in references_ieee.format_entry(
            "k", "T", "2024", {"journal": "J", "pages": "7"}
        )

    def test_markdown_emphasis_in_a_value_is_escaped(self):
        entry = references_ieee.format_entry("k", "The C_str_ and A*B Problem", "2024", {})
        assert r"C\_str\_" in entry
        assert r"A\*B" in entry

    def test_entry_with_nothing_but_a_citekey_still_renders(self):
        assert references_ieee.format_entry("k", "", "", {}) == "k."


class TestFormatNumbers:
    @pytest.mark.parametrize(
        "numbers,expected",
        [
            ([1], "[1]"),
            ([1, 2], "[1], [2]"),
            ([3, 4, 5], "[3]–[5]"),
            ([3, 4, 5, 6], "[3]–[6]"),
            ([1, 3, 4, 5, 7], "[1], [3]–[5], [7]"),
            ([5, 3, 4, 3], "[3]–[5]"),
            ([9, 1], "[1], [9]"),
        ],
    )
    def test_ieee_contraction_rules(self, numbers, expected):
        assert references_renumber._format_numbers(numbers) == expected


def _comment_before_each_paragraph(text: str) -> str:
    return "\n\n".join(f"<!-- note {n} -->\n{part}" for n, part in enumerate(text.split("\n\n")))


class TestRenumberAroundCommentLines:
    @pytest.mark.parametrize("name", ["survey.md", "staleness-chapter.md", "staleness-tutorial.md"])
    def test_comment_lines_change_no_number_in_a_sample_draft(self, name):
        text = (SAMPLE_SURVEY / "dt-overview" / name).read_text(encoding="utf-8")
        numbers = {key: n for n, key in enumerate(references.used_citekeys(text), start=1)}
        assert numbers
        renumbered = references.renumber(_comment_before_each_paragraph(text), numbers)
        assert renumbered == _comment_before_each_paragraph(references.renumber(text, numbers))

    def test_a_citation_only_the_comment_block_reading_sees_is_renumbered(self):
        text = "<!---->[](@sample_dt_sync_2023)\n -\n`\n"
        assert references.renumber(text, {"sample_dt_sync_2023": 1}) == "<!---->[]([1])\n -\n`\n"


class TestRenumber:
    NUMBERS = {"a": 1, "b": 2, "c": 3, "d": 4, "e": 5, "g": 7}

    @pytest.mark.parametrize(
        "text,expected",
        [
            ("Claim [@a].", "Claim [1]."),
            ("Pair [@a; @b].", "Pair [1], [2]."),
            ("Run [@c; @d; @e].", "Run [3]–[5]."),
            ("Mixed [@a; @c; @d; @e; @g].", "Mixed [1], [3]–[5], [7]."),
            ("Suppressed [-@a].", "Suppressed [1]."),
            ("Bare @a here.", "Bare [1] here."),
            ("Locator [see @a, p. 33].", "Locator [see [1], p. 33]."),
            ("Locator [@a, p. 33].", "Locator [1, p. 33]."),
            ("Spaces [ @a ; @b ].", "Spaces [1], [2]."),
        ],
    )
    def test_marker_forms(self, text, expected):
        assert references.renumber(text, self.NUMBERS) == expected

    def test_a_group_holding_a_punctuated_key_renumbers_whole(self):
        assert references.renumber("[@smith:2020]", {"smith:2020": 1}) == "[1]"

    def test_a_locator_group_holding_a_punctuated_key_renumbers_whole(self):
        assert references.renumber("[@doe.2020, p. 33]", {"doe.2020": 4}) == "[4, p. 33]"

    @pytest.mark.parametrize(
        "text,numbers,expected",
        [
            ("[@3dprinting_2020]", {"3dprinting_2020": 2}, "[2]"),
            ("[@_internal2020]", {"_internal2020": 2}, "[2]"),
            ("[@3dprinting_2020; @a]", {"3dprinting_2020": 2, "a": 1}, "[1], [2]"),
        ],
    )
    def test_a_group_holding_a_digit_or_underscore_first_key_renumbers_whole(
        self, text, numbers, expected
    ):
        assert references.renumber(text, numbers) == expected

    def test_a_locator_group_holding_a_digit_first_key_renumbers_whole(self):
        assert references.renumber("[@3dprinting_2020, p. 33]", {"3dprinting_2020": 2}) == (
            "[2, p. 33]"
        )

    def test_a_digit_first_key_beside_an_unnumbered_punctuated_one(self):
        assert references.renumber(
            "[@3dprinting_2020] [@smith:2020]", {"3dprinting_2020": 2, "smith": 1}
        ) == ("[2] [@smith:2020]")

    @pytest.mark.parametrize(
        "text, expected",
        [
            pytest.param(
                "Unknown [@zzz].", "Unknown [@zzz].", id="a key with no number is left alone"
            ),
            pytest.param(
                "Bare @zzz here.", "Bare @zzz here.", id="a bare key with no number is left alone"
            ),
            pytest.param(
                "[@a; @zzz]", "[@a; @zzz]", id="a group is left alone if any key is unnumbered"
            ),
            pytest.param(
                "[@zzz, p. 33]",
                "[@zzz, p. 33]",
                id="a locator group is left alone if the key is unnumbered",
            ),
            pytest.param(
                "Use `[@a]` for this. Real [@b].",
                "Use `[@a]` for this. Real [2].",
                id="a citation inside an inline code span is untouched",
            ),
            pytest.param(
                "[@a <!-- n --> ]", "[[1] <!-- n --> ]", id="a comment inside a group is kept"
            ),
            pytest.param(
                "See [@a, see `x`] for the flag.",
                "See [1, see `x`] for the flag.",
                id="a locator carrying a code span keeps it verbatim",
            ),
        ],
    )
    def test_what_renumbering_leaves_and_changes(self, text, expected):
        assert references.renumber(text, self.NUMBERS) == expected

    def test_an_email_address_is_not_a_citation(self):
        numbers = dict(self.NUMBERS, gmail=9, example=8)
        text = "Write to <prasad.talasila@gmail.com> or name@example.com about [@a]."
        assert (
            references.renumber(text, numbers)
            == "Write to <prasad.talasila@gmail.com> or name@example.com about [1]."
        )

    def test_renumbers_exactly_what_the_gate_counts(self):
        text = "A [@a]. B [-@b]. C @c. Code `[@d]`. Mail x@e.com."
        numbers = {k: i for i, k in enumerate("abcde", start=1)}
        out = references.renumber(text, numbers)
        assert out.count("[") - out.count("`[") == len(references.used_citekeys(text))

    def test_a_citation_inside_a_code_fence_is_untouched(self):
        text = "Write:\n\n```markdown\n[@a]\n```\n\nReal [@b].\n"
        assert (
            references.renumber(text, self.NUMBERS)
            == "Write:\n\n```markdown\n[@a]\n```\n\nReal [2].\n"
        )

    @pytest.mark.parametrize(
        "text,expected",
        [
            ("[@{brace.one}] and @{brace_two}.", "[1] and [2]."),
            ("[@plain; @{brace.one}]", "[1], [3]"),
            ("[@{brace.one}, p. 3]", "[1, p. 3]"),
            ("[@müller_2020] and pre-@plain", "[4] and pre-[3]"),
            ("(@ex) An example.\n\nSee @ex and [@ex].", "(@ex) An example.\n\nSee @ex and [5]."),
        ],
    )
    def test_the_gates_own_citations_renumber(self, text, expected):
        numbers = {"brace.one": 1, "brace_two": 2, "plain": 3, "müller_2020": 4, "ex": 5}
        assert references.renumber(text, numbers) == expected


class TestNumberedMarkdown:
    def _seed(self, con):
        for key, title, year in [("b2024", "B Paper", "2024"), ("a2023", "A Paper", "2023")]:
            ledger.upsert_reference(
                con,
                make_reference(
                    citekey=key,
                    title=title,
                    year=year,
                    fields={"author": "Doe, Jane", "journal": "J. Things"},
                ),
            )

    def test_numbers_body_and_rebuilds_the_list_without_citekey_labels(self, ledger_con):
        self._seed(ledger_con)
        out = references.numbered_markdown("# T\n\nOne [@b2024]. Two [@a2023].\n", ledger_con)

        assert "One [1]. Two [2]." in out
        assert '[1] J. Doe, "B Paper," *J. Things*, 2024.' in out
        assert "`b2024`" not in out
        assert "[@" not in out

    def test_replaces_an_existing_section_and_keeps_its_heading(self, ledger_con):
        self._seed(ledger_con)
        draft = (
            "One [@b2024].\n\n## 6. References\n\n"
            '[1] J. Doe, "B Paper," *J. Things*, 2024. `b2024`\n'
        )
        out = references.numbered_markdown(draft, ledger_con)

        assert out.count("References") == 1
        assert "## 6. References" in out
        assert "`b2024`" not in out

    def test_replaces_a_bibliography_section_and_keeps_its_title(self, ledger_con):
        self._seed(ledger_con)
        draft = (
            "One [@b2024].\n\n## Bibliography\n\n"
            '[1] J. Doe, "B Paper," *J. Things*, 2024. `b2024`\n'
        )
        out = references.numbered_markdown(draft, ledger_con)

        assert "## Bibliography" in out
        assert "References" not in out
        assert out.count("[1] J. Doe") == 1

    def test_an_explicit_heading_overrides_the_drafts_own(self, ledger_con):
        self._seed(ledger_con)
        draft = "One [@b2024].\n\n## 6. References\n\n[1] old entry\n"
        out = references.numbered_markdown(draft, ledger_con, heading="Further reading")
        assert "## Further reading" in out
        assert "6. References" not in out

    def test_a_draft_with_no_citations_is_returned_unchanged(self, ledger_con):
        assert (
            references.numbered_markdown("# T\n\nJust prose.\n", ledger_con)
            == "# T\n\nJust prose.\n"
        )

    def test_an_uncited_draft_keeps_a_references_section_it_already_had(self, ledger_con):
        draft = "# T\n\nJust prose.\n\n## References\n\n- A hand-written pointer\n"
        assert references.numbered_markdown(draft, ledger_con) == draft

    def test_numbering_follows_first_appearance_not_the_ledger(self, ledger_con):
        self._seed(ledger_con)
        out = references.numbered_markdown("First [@a2023]. Then [@b2024].\n", ledger_con)
        assert "First [1]. Then [2]." in out
        assert out.index("A Paper") < out.index("B Paper")

    def test_content_after_an_existing_section_survives(self, ledger_con):
        self._seed(ledger_con)
        draft = "One [@b2024].\n\n## References\n\n[1] old entry\n\n## Appendix\n\nSupplementary.\n"
        out = references.numbered_markdown(draft, ledger_con)
        assert "## Appendix" in out
        assert "Supplementary." in out
        assert out.index("## References") < out.index("## Appendix")

    def test_a_citekey_cited_only_in_the_surviving_tail_is_still_numbered(self, ledger_con):
        self._seed(ledger_con)
        draft = (
            "Body cites [@b2024].\n\n## References\n\n[1] old\n\n"
            "## Appendix\n\nAlso cites [@a2023] here.\n"
        )
        out = references.numbered_markdown(draft, ledger_con)
        assert "[@" not in out
        assert "Body cites [1]." in out
        assert "Also cites [2] here." in out
        assert '[2] J. Doe, "A Paper," *J. Things*, 2023.' in out


class TestWriteNumbered:
    def test_writes_into_the_output_directory_and_leaves_the_draft_alone(
        self, isolated_config, tmp_path
    ):
        con = ledger.connect()
        ledger.upsert_reference(
            con, make_reference(citekey="smith2024", title="A Paper", year="2024")
        )
        con.close()

        draft = content_draft(isolated_config, "draft.md")
        original = "Body [@smith2024].\n"
        draft.write_text(original)
        out_dir = tmp_path / "rendered"

        out_path = references.write_numbered(draft, out_dir)

        assert out_path == out_dir / "draft.md"
        assert "Body [1]." in out_path.read_text()
        assert draft.read_text() == original, "the gated source must not be rewritten"

    def test_a_text_override_is_numbered_instead_of_the_file_on_disk(
        self, isolated_config, tmp_path
    ):
        con = ledger.connect()
        ledger.upsert_reference(
            con, make_reference(citekey="smith2024", title="A Paper", year="2024")
        )
        con.close()

        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("Unsubstituted [@smith2024].\n")
        out_dir = tmp_path / "rendered"

        out_path = references.write_numbered(draft, out_dir, text="Substituted [@smith2024].\n")

        assert "Substituted [1]." in out_path.read_text()


class TestBuildSection:
    def test_builds_formatted_entries_in_given_order(self, ledger_con):
        ledger.upsert_reference(
            ledger_con, make_reference(citekey="b2024", title="B Paper", year="2024")
        )
        ledger.upsert_reference(
            ledger_con, make_reference(citekey="a2024", title="A Paper", year="2023")
        )

        section = references.build_section(["b2024", "a2024"], ledger_con)
        lines = section.splitlines()
        assert lines[0] == "## References"
        assert "[1] *B Paper*, 2024. `b2024`" in section
        assert "[2] *A Paper*, 2023. `a2024`" in section
        assert section.index("b2024") < section.index("a2024")

    def test_entry_uses_the_full_bib_fields_when_the_ledger_has_them(self, ledger_con):
        ledger.upsert_reference(
            ledger_con,
            make_reference(
                citekey="doe2024",
                title="Digital Twins as a Service",
                year="2024",
                fields={
                    "author": "Doe, Jane and Roe, Richard",
                    "journal": "IEEE Trans. Testing",
                    "volume": "3",
                    "number": "2",
                    "pages": "11--20",
                    "abstract": "Not part of a reference entry.",
                },
            ),
        )
        section = references.build_section(["doe2024"], ledger_con)
        assert (
            '[1] J. Doe and R. Roe, "Digital Twins as a Service," '
            "*IEEE Trans. Testing*, vol. 3, no. 2, pp. 11–20, 2024. `doe2024`"
        ) in section
        assert "abstract" not in section.lower()

    def test_entry_falls_back_to_title_and_year_without_bib_fields(self, ledger_con):
        ledger.upsert_reference(
            ledger_con, make_reference(citekey="bare2024", title="A Paper", year="2024")
        )
        ledger_con.execute("UPDATE items SET bib_fields = NULL WHERE citekey = 'bare2024'")
        section = references.build_section(["bare2024"], ledger_con)
        assert "[1] *A Paper*, 2024. `bare2024`" in section

    def test_entry_survives_unparseable_bib_fields(self, ledger_con):
        ledger.upsert_reference(
            ledger_con, make_reference(citekey="bad2024", title="A Paper", year="2024")
        )
        ledger_con.execute("UPDATE items SET bib_fields = 'not json' WHERE citekey = 'bad2024'")
        section = references.build_section(["bad2024"], ledger_con)
        assert "[1] *A Paper*, 2024. `bad2024`" in section

    def test_custom_heading(self, ledger_con):
        ledger.upsert_reference(ledger_con, make_reference(citekey="a2024"))
        section = references.build_section(["a2024"], ledger_con, heading="6. References")
        assert section.startswith("## 6. References")

    def test_missing_citekey_raises_keyerror(self, ledger_con):
        ledger.upsert_reference(ledger_con, make_reference(citekey="a2024"))
        with pytest.raises(KeyError, match="fabricated2024"):
            references.build_section(["a2024", "fabricated2024"], ledger_con)

    def test_missing_citekey_raises_the_dedicated_subclass(self, ledger_con):
        with pytest.raises(reference_entries.MissingCitekey):
            references.build_section(["fabricated2024"], ledger_con)


class TestApply:
    def test_a_hand_built_bibliography_is_replaced_not_followed_by_a_second_list(
        self, isolated_config
    ):
        con = ledger.connect()
        ledger.upsert_reference(
            con, make_reference(citekey="smith2024", title="A Paper", year="2024")
        )
        con.close()
        draft = content_draft(isolated_config, "tutorial.md")
        draft.write_text(
            "# Lesson\n\n## Where to go next\n\nA filter helps [@smith2024].\n\n"
            "## Bibliography\n\n[1] A Paper, 2024. `smith2024`\n"
        )
        references.build_references(str(draft))

        text = draft.read_text()
        assert "## Bibliography" not in text
        assert text.count("## References") == 1
        assert text.count("[1] ") == 1

    def test_references_is_refused_while_a_carry_names_the_draft(self, isolated_config):
        con = ledger.connect()
        ledger.upsert_reference(
            con, make_reference(citekey="smith2024", title="A Paper", year="2024")
        )
        con.close()
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("Body text citing [@smith2024].\n")
        folder = _steps.journal_dir()
        folder.mkdir(exist_ok=True)
        step = {"op": "write", "path": _steps._relative(draft)}
        (folder / "tx.committed.json").write_text(json.dumps({"steps": [step]}), encoding="utf-8")
        with pytest.raises(Conflict, match="still has files to place here"):
            references.build_references(str(draft))
        assert draft.read_text() == "Body text citing [@smith2024].\n"

    def test_the_draft_is_written_atomically(self, isolated_config, monkeypatch):
        con = ledger.connect()
        ledger.upsert_reference(
            con, make_reference(citekey="smith2024", title="A Paper", year="2024")
        )
        con.close()
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("Body text citing [@smith2024].\n")
        written = []
        monkeypatch.setattr(_steps, "write_atomically", lambda p, t: written.append((p, t)))
        references.build_references(str(draft))
        assert written and written[0][0] == draft and b"## References" in written[0][1]
        assert draft.read_text() == "Body text citing [@smith2024].\n"

    def test_no_citekeys_returns_message_and_leaves_file_untouched(self, isolated_config, tmp_path):
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("Just prose, nothing cited.\n")
        assert references.build_references(str(draft))["citekeys"] == []
        assert draft.read_text() == "Just prose, nothing cited.\n"

    def test_appends_section_when_none_exists(self, isolated_config, tmp_path):
        con = ledger.connect()
        ledger.upsert_reference(
            con, make_reference(citekey="smith2024", title="A Paper", year="2024")
        )
        con.close()

        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("Body text citing [@smith2024].\n")
        result = references.build_references(str(draft))

        text = draft.read_text()
        assert result["citekeys"] == ["smith2024"]
        assert "## References" in text
        assert "[1] *A Paper*, 2024. `smith2024`" in text
        assert text.index("Body text") < text.index("## References")

    def test_replaces_existing_section_idempotently(self, isolated_config, tmp_path):
        con = ledger.connect()
        ledger.upsert_reference(
            con, make_reference(citekey="smith2024", title="A Paper", year="2024")
        )
        con.close()

        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("Body text citing [@smith2024].\n\n## References\n\n- stale entry\n")
        references.build_references(str(draft))
        first_pass = draft.read_text()
        assert first_pass.count("## References") == 1
        assert "stale entry" not in first_pass

        references.build_references(str(draft))
        second_pass = draft.read_text()
        assert second_pass.count("## References") == 1
        assert second_pass == first_pass

    def test_content_after_an_existing_section_survives(self, isolated_config, tmp_path):
        con = ledger.connect()
        ledger.upsert_reference(
            con, make_reference(citekey="smith2024", title="A Paper", year="2024")
        )
        con.close()

        draft = content_draft(isolated_config, "draft.md")
        draft.write_text(
            "Body text citing [@smith2024].\n\n"
            "## References\n\n- stale entry\n\n"
            "## Appendix\n\nSupplementary material.\n"
        )
        references.build_references(str(draft))

        text = draft.read_text()
        assert "## Appendix" in text
        assert "Supplementary material." in text
        assert text.index("## References") < text.index("## Appendix")

    def test_a_setext_appendix_after_the_section_survives(self, isolated_config):
        draft = _cited_draft(isolated_config)
        draft.write_text(
            "A claim [@sample_dt_overview_2024].\n\n## References\n\n[1] old\n\n"
            "Appendix A: Proofs\n=====\n\nImportant appendix text.\n"
        )
        references.build_references(str(draft))

        text = draft.read_text()
        assert text.endswith("\n\nAppendix A: Proofs\n=====\n\nImportant appendix text.\n")
        assert "[1] old" not in text

    def test_a_setext_references_section_is_replaced_not_followed_by_another(self, isolated_config):
        draft = _cited_draft(isolated_config)
        draft.write_text(
            "A claim [@sample_dt_overview_2024].\n\nReferences\n==========\n\n[1] old\n"
        )
        references.build_references(str(draft))

        text = draft.read_text()
        assert text.count("References") == 1
        assert "[1] old" not in text and "`sample_dt_overview_2024`" in text

    @pytest.mark.parametrize(
        "heading", [" ## References", "   # Bibliography {-}", "  ##References"]
    )
    def test_an_indented_list_is_replaced_and_a_second_run_changes_nothing(
        self, isolated_config, heading
    ):
        draft = _cited_draft(isolated_config)
        draft.write_text(
            f"A claim [@sample_dt_overview_2024].\n\n{heading}\n\n[1] old\n\n## Appendix\n\nKept.\n"
        )
        references.build_references(str(draft))
        once = draft.read_text()
        assert once.count("## References") == 1 and once.endswith("## Appendix\n\nKept.\n")
        assert "old" not in once and heading not in once.splitlines()
        references.build_references(str(draft))
        assert draft.read_text() == once

    def test_a_draft_that_starts_with_its_section_gets_no_blank_lines_above_it(
        self, isolated_config
    ):
        draft = _cited_draft(isolated_config)
        draft.write_text(
            "## References\n\n[1] old\n\n## Appendix\n\nA claim [@sample_dt_overview_2024].\n"
        )
        references.build_references(str(draft))
        assert draft.read_text().startswith("## References\n\n[1] ")

    def test_a_tex_draft_is_refused_and_left_unchanged(self, isolated_config):
        draft = _cited_draft(isolated_config, "chapter.tex")
        body = "A claim \\citep{sample_dt_overview_2024}.\n"
        draft.write_text(body)
        with pytest.raises(UsageRefused, match="LaTeX") as refused:
            references.build_references(str(draft))
        assert refused.value.exit_code == 2
        assert draft.read_text() == body


class TestOwnHeading:
    @pytest.mark.parametrize(
        "text,heading",
        [
            ("# D\n\n## 6. References\n\n[1] X.\n", "6. References"),
            ("# D\n\n# Works cited\n", "Works cited"),
            ("# D\n\nBibliography\n====\n", "Bibliography"),
            ("# D\n\n## References {-}\n", "References {-}"),
            (
                '# D\n\n## 6. References {#refs .x k="v w"} ##\n',
                '6. References {#refs .x k="v w"} ##',
            ),
            ("# D\n\n## Works cited ## {#refs}\n", "Works cited ## {#refs}"),
            ("# D\n\n## References ##\n", "References ##"),
            ("# D\n\n## References {see below}\n", None),
            ("# D\n\n## References#\n", None),
            ("# D\n\n## Sources\n", None),
        ],
    )
    def test_is_the_sections_heading_without_its_marks(self, text, heading):
        assert references_section.own_heading(text) == heading


class TestPlanReferences:
    def test_it_holds_what_would_be_written_and_writes_nothing(self, isolated_config):
        draft = _cited_draft(isolated_config)
        body = "A claim [@sample_dt_overview_2024].\n\n# 6. References\n\n[1] old\n"
        draft.write_text(body)
        plan = references.plan_references(str(draft), "6. References")
        assert plan.citekeys == ["sample_dt_overview_2024"]
        assert plan.replaces == "# 6. References"
        assert "## 6. References" in plan.text and "[1] old" not in plan.text
        assert draft.read_text() == body

    def test_a_draft_with_no_section_has_none_to_replace(self, isolated_config):
        draft = _cited_draft(isolated_config)
        draft.write_text("A claim [@sample_dt_overview_2024].\n")
        assert references.plan_references(str(draft), "References").replaces is None


class TestSaid:
    def test_it_names_the_heading_and_counts_the_papers(self, isolated_config):
        draft = _cited_draft(isolated_config)
        draft.write_text("A claim [@sample_dt_overview_2024].\n")
        said = references.build_references(str(draft), "6. References")["said"]
        assert said == "Wrote the section 6. References. It lists the one paper the draft cites."

    def test_it_counts_more_than_one(self, isolated_config, ledger_con):
        for key in ("sample_dt_overview_2024", "sample_dt_sync_2023"):
            ledger.upsert_reference(ledger_con, make_reference(citekey=key))
        ledger_con.commit()
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("One [@sample_dt_overview_2024], two [@sample_dt_sync_2023].\n")
        said = references.build_references(str(draft))["said"]
        assert said == "Wrote the section References. It lists the 2 papers the draft cites."

    def test_nothing_cited_is_nothing_written(self, isolated_config):
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("Just prose.\n")
        said = references.build_references(str(draft))["said"]
        assert said == "The draft cites no paper, so no references were written."

    def test_a_paper_cited_only_in_the_reference_section_is_told_apart(self, isolated_config):
        draft = content_draft(isolated_config, "draft.md")
        text = "Just prose.\n\n## References\n\n1. [@sample_dt_overview_2024]\n"
        draft.write_text(text, encoding="utf-8")
        said = references.build_references(str(draft))["said"]
        assert said == (
            "The draft cites no paper outside its reference section, so no references were written."
        )
        assert draft.read_text(encoding="utf-8") == text


class TestHeadingGiven:
    @pytest.mark.parametrize("heading", ["", "   ", "\u00a0"])
    def test_a_blank_one_is_refused(self, isolated_config, heading):
        draft = _cited_draft(isolated_config)
        draft.write_text(CLAIM)
        with pytest.raises(UsageRefused, match="^The heading is blank: give it a word"):
            references.build_references(str(draft), heading)
        assert draft.read_text() == CLAIM

    @pytest.mark.parametrize("mark", ["\n", "\r", "\t", "\x00", "\x1c", "\x85", "\u2028", "\u2029"])
    def test_a_line_break_or_control_character_is_refused(self, isolated_config, mark):
        draft = _cited_draft(isolated_config)
        draft.write_text(CLAIM)
        with pytest.raises(UsageRefused, match="must be one line, with no line break"):
            references.build_references(str(draft), f"References{mark}# More")
        assert draft.read_text() == CLAIM

    def test_spaces_around_it_are_left_out(self, isolated_config):
        draft = _cited_draft(isolated_config)
        draft.write_text(CLAIM)
        said = references.build_references(str(draft), "  6. References ")["said"]
        assert "the section 6. References." in said
        assert "\n## 6. References\n" in draft.read_text()


class TestOtherSections:
    def _plan(self, isolated_config, rest, heading):
        draft = _cited_draft(isolated_config)
        draft.write_bytes(f"{CLAIM}\n{rest}".encode())
        return references.plan_references(str(draft), heading)

    @pytest.mark.parametrize(
        "own", ["## References {-}", "## References ##", "# 6. References {#r}"]
    )
    def test_a_trailing_mark_does_not_hide_the_section(self, isolated_config, own):
        plan = self._plan(isolated_config, f"{own}\n\n[1] old\n", own.lstrip("# "))
        assert plan.replaces == own
        assert "[1] old" not in plan.text
        assert plan.text.count("References") == 1
        assert f"## {own.lstrip('# ')}\n" in plan.text

    @pytest.mark.parametrize(
        "held", ["## Sources", "### sources ##", "## Sources {#s}", "Sources\n---"]
    )
    def test_an_ordinary_section_of_that_name_is_told(self, isolated_config, held):
        assert self._plan(isolated_config, f"{held}\n\nText.\n", "Sources").namesake is True

    @pytest.mark.parametrize("held", ["## Other", "```\n## Sources\n```"])
    def test_no_other_is(self, isolated_config, held):
        assert self._plan(isolated_config, f"{held}\n\nText.\n", "Sources").namesake is False

    def test_the_section_replaced_is_no_namesake(self, isolated_config):
        plan = self._plan(isolated_config, "## References\n\n[1] old\n", "References")
        assert (plan.namesake, plan.more) == (False, 0)

    def test_a_second_reference_list_is_counted_and_kept(self, isolated_config):
        rest = "## References\n\nold\n\n## Bibliography\n\nkept\n"
        plan = self._plan(isolated_config, rest, "References")
        assert (plan.namesake, plan.more) == (False, 1)
        assert "kept" in plan.text


class TestLineEndings:
    def test_a_crlf_draft_keeps_its_own_and_the_section_takes_them(self, isolated_config):
        draft = _cited_draft(isolated_config)
        body = f"{CLAIM}\n## References\n\nold\n\n## Appendix\n\nKept.\n"
        draft.write_bytes(body.replace("\n", "\r\n").encode())
        references.build_references(str(draft))
        written = draft.read_bytes()
        assert written.count(b"\n") == written.count(b"\r\n")
        assert written.endswith(b"\r\n\r\n## Appendix\r\n\r\nKept.\r\n")
        assert b"old" not in written
        references.build_references(str(draft))
        assert draft.read_bytes() == written

    def test_an_lf_draft_gets_no_other(self, isolated_config):
        draft = _cited_draft(isolated_config)
        draft.write_bytes(CLAIM.encode())
        references.build_references(str(draft))
        assert b"\r" not in draft.read_bytes()

    def test_a_draft_changed_after_it_was_read_is_left_alone(self, isolated_config, monkeypatch):
        draft = _cited_draft(isolated_config)
        draft.write_text(CLAIM)
        build = references.build_section

        def meanwhile(*args, **more):
            draft.write_text("Mine.\n")
            return build(*args, **more)

        monkeypatch.setattr(references, "build_section", meanwhile)
        with pytest.raises(Conflict, match="changed while this command ran"):
            references.build_references(str(draft))
        assert draft.read_text() == "Mine.\n"


class TestWhatIsCited:
    def test_a_key_cited_only_in_the_replaced_section_is_not_the_drafts(
        self, isolated_config, ledger_con
    ):
        ledger.upsert_reference(ledger_con, make_reference(citekey="sample_dt_sync_2023"))
        ledger_con.commit()
        draft = _cited_draft(isolated_config)
        draft.write_text(f"{CLAIM}\n## References\n\nSee [@sample_dt_sync_2023].\n")
        assert references.build_references(str(draft))["citekeys"] == ["sample_dt_overview_2024"]
        assert "sample_dt_sync_2023" not in draft.read_text()

    def test_a_key_cited_in_an_appendix_after_it_is(self, isolated_config, ledger_con):
        ledger.upsert_reference(ledger_con, make_reference(citekey="sample_dt_sync_2023"))
        ledger_con.commit()
        draft = _cited_draft(isolated_config)
        appendix = "## Appendix\n\nSee [@sample_dt_sync_2023].\n"
        draft.write_text(f"{CLAIM}\n## References\n\nold\n\n{appendix}")
        found = references.build_references(str(draft))["citekeys"]
        assert found == ["sample_dt_overview_2024", "sample_dt_sync_2023"]

    def test_a_draft_whose_only_citations_are_in_that_section_is_left_alone(self, isolated_config):
        draft = _cited_draft(isolated_config)
        body = "# D\n\nText.\n\n## References\n\nSee [@sample_dt_overview_2024].\n"
        draft.write_text(body)
        assert references.build_references(str(draft))["citekeys"] == []
        assert draft.read_text() == body


CLAIM = "A claim [@sample_dt_overview_2024].\n"


def _cited_draft(isolated_config, name="draft.md"):
    con = ledger.connect()
    ledger.upsert_reference(
        con, make_reference(citekey="sample_dt_overview_2024", title="A Paper", year="2024")
    )
    con.close()
    return content_draft(isolated_config, name)


class TestInputsAreConfinedToContent:
    def test_a_draft_outside_the_content_directory_is_refused(self, isolated_config, tmp_path):
        loose = tmp_path / "loose.md"
        loose.write_text("A claim [@a_2024].\n")
        with pytest.raises(references.config.OutsideContentDir, match="outside the content"):
            references.build_references(str(loose))

    def test_a_draft_anywhere_under_content_is_accepted(self, isolated_config):
        con = ledger.connect()
        ledger.upsert_reference(con, make_reference(citekey="a_2024", title="A Paper", year="2024"))
        con.close()
        scratch = isolated_config.CONTENT_DIR / "scratch" / "notes.md"
        scratch.parent.mkdir(parents=True)
        scratch.write_text("A claim [@a_2024].\n")

        references.build_references(str(scratch))

        assert "a_2024" in scratch.read_text()


class TestBuildReferences:
    def test_a_cited_key_the_ledger_lacks_is_not_found_without_quotes(
        self, isolated_config, ledger_con
    ):
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("[@fabricated2024]\n", encoding="utf-8")

        with pytest.raises(NotFound) as raised:
            references.build_references(str(draft))

        assert str(raised.value).startswith("citekey(s) cited")
        assert "fabricated2024" in str(raised.value)
        assert isinstance(raised.value.__cause__, KeyError)
        assert draft.read_text(encoding="utf-8") == "[@fabricated2024]\n"


class TestAPathNamingNoFile:
    def test_a_missing_draft_is_not_found_exit_2(self, isolated_config):
        missing = isolated_config.CONTENT_DIR / "drafts" / "missing.md"

        with pytest.raises(NotFound) as raised:
            references.build_references(str(missing))

        assert str(raised.value) == f"references: no such file: {missing}"
        assert raised.value.exit_code == 2
        assert raised.value.envelope["verb"] == "draft references"

    def test_a_directory_is_refused_as_one(self, isolated_config):
        folder = isolated_config.CONTENT_DIR / "drafts"
        folder.mkdir(parents=True)

        with pytest.raises(NotFound) as raised:
            references.build_references(str(folder))

        assert str(raised.value) == f"references: is a directory: {folder}"
        assert raised.value.exit_code == 2

    def test_a_missing_draft_outside_content_is_refused_as_missing(self, isolated_config, tmp_path):
        nowhere = tmp_path / "nowhere.md"

        with pytest.raises(NotFound) as raised:
            references.build_references(str(nowhere))

        assert str(raised.value) == f"references: no such file: {nowhere}"

    def test_a_missing_draft_wins_over_an_unreadable_ledger(self, isolated_config):
        ledger.connect().close()
        damage_past_the_header(isolated_config.LEDGER_PATH)
        missing = isolated_config.CONTENT_DIR / "missing.md"

        with pytest.raises(NotFound) as raised:
            references.build_references(str(missing))

        assert raised.value.exit_code == 2


def test_a_key_only_the_old_list_cites_is_not_listed(monkeypatch):
    monkeypatch.setattr(references, "entries", lambda keys, con: dict.fromkeys(keys, "entry"))
    body = "# D\n\nA claim [@sample_dt_sync_2023].\n\n## References\n\n"
    listed = "- [@sample_dt_sync_2023] A.\n- [@sample_dt_overview_2024] B.\n"
    assert references.numbered_markdown(body + listed, None).count("entry") == 1
    only_listed = "# D\n\nNo claim.\n\n## References\n\n" + listed
    assert references.numbered_markdown(only_listed, None) == only_listed
