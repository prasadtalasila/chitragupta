import sqlite3
import time

import pytest

from chitragupta.core import refusals
from chitragupta.core.draft import citation_gate
from chitragupta.core.corpus import ledger

from tests.conftest import add_citable, content_draft, make_reference
from tests.ledger_faults import damage_past_the_header

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"


class TestExtractLatexCitations:
    @pytest.mark.parametrize(
        "cmd",
        [
            "cite",
            "citep",
            "citet",
            "parencite",
            "textcite",
            "autocite",
            "citeauthor",
            "citeyear",
            "citealp",
            "citealt",
            "footcite",
            "smartcite",
            "fullcite",
            "nocite",
            "citenum",
            "citeyearpar",
        ],
    )
    def test_all_recognized_commands(self, cmd):
        assert citation_gate.extract_citekeys_from_line(f"\\{cmd}{{smith2024}}") == ["smith2024"]

    @pytest.mark.parametrize("cmd", ["Citep", "Citet", "Textcite", "Parencite"])
    def test_capitalized_biblatex_forms(self, cmd):
        assert citation_gate.extract_citekeys_from_line(f"\\{cmd}{{smith2024}}") == ["smith2024"]

    def test_starred_variant(self):
        assert citation_gate.extract_citekeys_from_line("\\citep*{smith2024}") == ["smith2024"]

    def test_multiple_keys_comma_separated(self):
        assert citation_gate.extract_citekeys_from_line("\\cite{a2024,b2024}") == ["a2024", "b2024"]

    def test_multiple_keys_with_spaces(self):
        assert citation_gate.extract_citekeys_from_line("\\cite{a2024, b2024}") == [
            "a2024",
            "b2024",
        ]

    def test_optional_bracket_args_before_key(self):
        assert citation_gate.extract_citekeys_from_line("\\citep[see][p.\\ 5]{smith2024}") == [
            "smith2024"
        ]

    def test_biblatex_multicite_second_group_is_caught(self):
        assert citation_gate.extract_citekeys_from_line("\\cites{a2024}{b2024}") == [
            "a2024",
            "b2024",
        ]

    def test_multicite_with_pre_post_notes_per_key(self):
        assert citation_gate.extract_citekeys_from_line(
            "\\parencites[see][p.\\ 3]{a2024}[cf.][p.\\ 9]{b2024}"
        ) == ["a2024", "b2024"]

    def test_multicite_in_a_document_reports_the_right_line(self):
        text = "Prose first.\n\\cites{a2024}{b2024} close the argument.\n"
        assert citation_gate.extract_citekeys(text) == [(2, "a2024"), (2, "b2024")]

    def test_braces_inside_a_between_group_bracket_note_are_not_keys(self):
        assert citation_gate.extract_citekeys_from_line("\\cites{a2024}[\\emph{cf}]{b2024}") == [
            "a2024",
            "b2024",
        ]

    def test_a_prose_brace_group_after_whitespace_is_not_a_second_key(self):
        assert citation_gate.extract_citekeys_from_line("\\citep{a2024} {emphasised}") == ["a2024"]

    def test_unrelated_command_not_matched(self):
        assert citation_gate.extract_citekeys_from_line("\\section{Introduction}") == []

    def test_plain_text_no_match(self):
        assert citation_gate.extract_citekeys_from_line("Just some prose.") == []

    @pytest.mark.parametrize(
        "text",
        [
            "\\citep {smith2024}",
            "\\citep [see]{smith2024}",
            "\\citep *{smith2024}",
        ],
    )
    def test_whitespace_between_command_and_arguments(self, text):
        assert citation_gate.extract_citekeys_from_line(text) == ["smith2024"]


class TestLatexCiteRegexBacktracking:
    def test_bracket_run_without_a_key_group_completes_fast(self):
        text = "\\cite" + " [a]" * 64 + " x"
        start = time.perf_counter()
        assert citation_gate.extract_citekeys(text) == [(1, "x")]
        assert time.perf_counter() - start < 2.0

    def test_paragraph_break_between_command_and_key_is_not_a_citation(self):
        assert citation_gate.extract_citekeys("\\citep\n\n{smith2024}\n") == []

    @pytest.mark.timeout(20)
    @pytest.mark.parametrize(
        "opener", ["\\cite[", "\\cite[{", "\\cite[{{", "\\cite(", "\\cite{a}[{"]
    )
    def test_a_run_of_unclosed_arguments_completes_fast(self, opener):
        text = opener * 30_000 + f" \\citep{{{OVERVIEW}}}"
        assert citation_gate.extract_citekeys(text)[-1] == (1, OVERVIEW)

    @pytest.mark.timeout(20)
    def test_a_run_of_brace_groups_in_an_unclosed_note_completes_fast(self):
        text = "\\cite[" + "{a}" * 60_000
        assert citation_gate.extract_citekeys(text) == []


class TestLatexOptionalArguments:
    @pytest.mark.parametrize(
        "text",
        [
            f"\\citep[see][{{p.~3]}}]{{{OVERVIEW}}}",
            f"\\cite[see {{\\emph{{a}} ]}}]{{{OVERVIEW}}}",
            f"\\cite[a{{]}}b][c]{{{OVERVIEW}}}",
            f"\\cite[\\]]{{{OVERVIEW}}}",
        ],
    )
    def test_a_bracket_inside_braces_does_not_end_an_optional_argument(self, text):
        assert citation_gate.extract_citekeys_from_line(text) == [OVERVIEW]

    @pytest.mark.parametrize(
        "text, kernel_and_natbib",
        [
            (f"\\citep[{{[p.~3]}}]{{{OVERVIEW}}}", "]"),
            (f"\\citep[{{\\emph{{a}} ]}}]{{{OVERVIEW}}}", "]"),
            (f"\\cite [{{]}}]\n{{{OVERVIEW}}}", "]"),
            (f"\\citep[{{a]b}}]{{{OVERVIEW}}}", "b"),
            (f"\\cite[{{see]{{{SYNC}}}}}]{{{OVERVIEW}}}", SYNC),
        ],
    )
    def test_a_first_note_that_is_one_brace_group_is_read_both_ways(self, text, kernel_and_natbib):
        keys = citation_gate.extract_citekeys_from_line(text)
        assert sorted(keys) == sorted([OVERVIEW, kernel_and_natbib])

    def test_a_key_both_readings_find_is_reported_once(self):
        text = f"\\citep[{{p.~3}}]{{{OVERVIEW}}}"
        assert citation_gate.extract_citekeys(text, latex=True) == [(1, OVERVIEW)]

    def test_a_later_note_that_is_one_brace_group_keeps_its_braces(self):
        text = (
            f"\\citep[see][{{p.~3]}}]{{{OVERVIEW}}} and \\cites{{{OVERVIEW}}}[{{a]}}][b]{{{SYNC}}}"
        )
        assert citation_gate.extract_citekeys_from_line(text) == [OVERVIEW, OVERVIEW, SYNC]

    def test_a_braced_bracket_between_two_key_groups_is_a_note(self):
        text = f"\\cites{{{OVERVIEW}}}[{{a]}}][b]{{{SYNC}}}"
        assert citation_gate.extract_citekeys_from_line(text) == [OVERVIEW, SYNC]

    def test_after_two_notes_a_multicite_takes_the_next_token_as_a_key(self):
        text = f"\\cites{{{OVERVIEW}}}[a][b][c]{{{SYNC}}}"
        assert citation_gate.extract_citekeys_from_line(text) == [OVERVIEW, "["]

    @pytest.mark.parametrize(
        "text",
        [
            f"\\cites(See)(){{{OVERVIEW}}}{{{SYNC}}}",
            f"\\cites(See)(){{{OVERVIEW}}}[p. 2]{{{SYNC}}}",
            f"\\parencites(a)(b)[c][d]{{{OVERVIEW}}}[e][f]{{{SYNC}}}",
            f"\\cites (See)\n(){{{OVERVIEW}}}{{{SYNC}}}",
        ],
    )
    def test_a_multicite_with_parenthesised_notes(self, text):
        assert citation_gate.extract_citekeys_from_line(text) == [OVERVIEW, SYNC]

    def test_a_third_parenthesised_group_is_not_a_note(self):
        assert citation_gate.extract_citekeys_from_line(f"\\cites(a)(b)(c){{{OVERVIEW}}}") == ["("]

    def test_a_citation_inside_another_citations_note_is_read(self):
        text = f"Shown\n\\citep[see also\n\\citealt{{{SYNC}}}]{{{OVERVIEW}}} and\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [(2, OVERVIEW), (3, SYNC)]

    def test_a_citation_inside_a_parenthesised_note_is_read(self):
        text = f"\\cites(see \\cite{{{SYNC}}})(){{{OVERVIEW}}}"
        assert citation_gate.extract_citekeys_from_line(text) == [OVERVIEW, SYNC]

    @pytest.mark.parametrize(
        "text, token",
        [
            (f"\\citeauthor (see \\cite{{{SYNC}}})", "("),
            (f"\\cite[see \\citealt{{{SYNC}}}] and no key", "a"),
            (f"\\cite[see \\citealt{{{SYNC}}}", None),
            (f"\\cites(a)(b)(see \\cite{{{SYNC}}})", "("),
        ],
    )
    def test_a_citation_inside_the_note_of_a_command_with_no_key_group_is_read(self, text, token):
        keys = citation_gate.extract_citekeys_from_line(text)
        assert keys == ([token] if token else []) + [SYNC]

    def test_a_citation_in_a_footnote_inside_a_note_is_read_with_the_outer_key(self):
        text = f"\\citep[\\textit{{cf.}} \\footnote{{\\citep[p]{{{SYNC}}}}}]{{{OVERVIEW}}}"
        assert citation_gate.extract_citekeys_from_line(text) == [OVERVIEW, SYNC]

    def test_an_unbalanced_brace_in_a_note_ends_it_at_the_next_bracket(self):
        assert citation_gate.extract_citekeys_from_line(f"\\cite[a{{b]{{{OVERVIEW}}}") == [OVERVIEW]

    def test_a_stray_closing_brace_in_a_note_is_passed_over(self):
        assert citation_gate.extract_citekeys_from_line(f"\\cite[a}}b]{{{OVERVIEW}}}") == [OVERVIEW]

    def test_a_note_that_never_closes_is_no_citation(self):
        assert citation_gate.extract_citekeys_from_line(f"\\cite[a {{{OVERVIEW}}}") == []


class TestLatexSingleTokenKeys:
    @pytest.mark.parametrize(
        "text, keys",
        [
            ("x \\cite a y", ["a"]),
            (f"x \\textcite {OVERVIEW} y", [OVERVIEW[0]]),
            (f"x \\citeauthor (see b) and \\citep {SYNC}.", ["(", SYNC[0]]),
            (f"x \\cite(see){{{OVERVIEW}}} y", ["("]),
            ("x \\cite]y", ["]"]),
            ("x \\cite\\relax y", ["\\relax"]),
            (f"x \\citep*~{{{OVERVIEW}}}", ["~"]),
            (f"x \\citep[p.~3] {SYNC}", [SYNC[0]]),
            ("x \\cite\n a", ["a"]),
        ],
    )
    def test_a_command_with_no_key_group_cites_the_next_token(self, text, keys):
        assert [key for _, key in citation_gate.extract_citekeys(text, latex=True)] == keys

    @pytest.mark.parametrize(
        "text",
        ["x \\cite} y", "x \\cite\n\n a", f"x \\cite[a {{{OVERVIEW}}}"],
    )
    def test_no_token_is_a_key_where_tex_reads_none(self, text):
        assert citation_gate.extract_citekeys(text, latex=True) == []

    @pytest.mark.parametrize(
        "text, keys",
        [
            (f"x \\cite{{\u00a0{OVERVIEW}}} y", [f"\u00a0{OVERVIEW}"]),
            (f"x \\cite\u00a0{OVERVIEW} y", ["\u00a0"]),
            (f"x \\cite{{{OVERVIEW},\u00a0{SYNC}}} y", [OVERVIEW, f"\u00a0{SYNC}"]),
            (f"x \\cite{{ {OVERVIEW} , {SYNC} }} y", [OVERVIEW, SYNC]),
        ],
    )
    def test_only_ascii_space_around_a_key_is_dropped(self, text, keys):
        assert [key for _, key in citation_gate.extract_citekeys(text, latex=True)] == keys

    def test_only_a_multicite_takes_parenthesised_notes(self):
        text = (
            f"\\cites(a)(b){{{OVERVIEW}}} \\footcitetexts(a)(b){{{SYNC}}} "
            f"\\parencite(a){{{FACTORY}}}"
        )
        assert citation_gate.extract_citekeys_from_line(text) == [OVERVIEW, SYNC, "("]

    def test_a_token_after_a_natbib_group_and_bracket_is_not_a_key(self):
        assert citation_gate.extract_citekeys_from_line(f"\\citep{{{OVERVIEW}}}[^1]. y") == [
            OVERVIEW
        ]


class TestExtractPandocCitations:
    def test_bracketed_single_key(self):
        assert citation_gate.extract_citekeys_from_line("Some claim [@smith2024].") == ["smith2024"]

    def test_bracketed_multiple_keys(self):
        assert citation_gate.extract_citekeys_from_line("[@a2024; @b2024]") == ["a2024", "b2024"]

    def test_bare_at_key(self):
        assert citation_gate.extract_citekeys_from_line("As @smith2024 showed...") == ["smith2024"]

    def test_suppress_author_form(self):
        assert citation_gate.extract_citekeys_from_line("Smith (-@smith2024) showed...") == [
            "smith2024"
        ]

    def test_digit_start_key_is_caught(self):
        assert citation_gate.extract_citekeys_from_line("[@3dprinting_2020]") == ["3dprinting_2020"]

    def test_underscore_start_key_is_caught(self):
        assert citation_gate.extract_citekeys_from_line("As @_draft2020 argued...") == [
            "_draft2020"
        ]

    def test_key_with_hyphens_and_underscores(self):
        assert citation_gate.extract_citekeys_from_line("[@jacoby_open-source_2023]") == [
            "jacoby_open-source_2023"
        ]

    def test_key_with_double_hyphen(self):
        assert citation_gate.extract_citekeys_from_line(
            "[@zech_digital-twins-as--service_2024]"
        ) == ["zech_digital-twins-as--service_2024"]

    def test_internal_colon_is_part_of_the_key(self):
        assert citation_gate.extract_citekeys_from_line("see [@smith:2020]") == ["smith:2020"]

    def test_internal_dot_is_part_of_the_key(self):
        assert citation_gate.extract_citekeys_from_line("as @doe.2020 showed") == ["doe.2020"]

    def test_internal_plus_is_part_of_the_key(self):
        assert citation_gate.extract_citekeys_from_line("as @a+b showed") == ["a+b"]

    def test_sentence_final_punctuation_is_not_part_of_the_key(self):
        assert citation_gate.extract_citekeys_from_line("shown by @key.") == ["key"]

    def test_group_mixes_plain_and_punctuated_keys(self):
        assert citation_gate.extract_citekeys_from_line("[@a; @b:c]") == ["a", "b:c"]

    def test_email_address_not_mistaken_for_citation(self):
        assert (
            citation_gate.extract_citekeys_from_line("Contact us at name@example.com for details.")
            == []
        )

    def test_email_alongside_real_citation(self):
        line = "See [@smith2024] or email name@example.com."
        assert citation_gate.extract_citekeys_from_line(line) == ["smith2024"]

    def test_mixed_latex_and_pandoc_on_one_line(self):
        line = "As shown \\citep{a2024} and also [@b2024]."
        assert citation_gate.extract_citekeys_from_line(line) == ["a2024", "b2024"]

    def test_latex_internal_at_macro_not_mistaken_for_citation(self):
        assert citation_gate.extract_citekeys_from_line(r"\@ifundefined{foo}{}{}") == []
        line = r"\makeatletter\@ifundefined{xetex}{}{}\makeatother"
        assert citation_gate.extract_citekeys_from_line(line) == []


class TestExtractCitekeysWholeDocument:
    def test_wrapped_citep_is_caught(self):
        text = "See \\citep{real_key,\n       fabricated_key} for details.\n"
        keys = [key for _, key in citation_gate.extract_citekeys(text)]
        assert sorted(keys) == ["fabricated_key", "real_key"]

    def test_document_where_every_citation_is_wrapped_and_fabricated(self):
        text = "\\citealp{totally_made_up_key,\n          another_fake} shown here.\n"
        keys = [key for _, key in citation_gate.extract_citekeys(text)]
        assert sorted(keys) == ["another_fake", "totally_made_up_key"]

    def test_line_number_points_at_match_start(self):
        text = "line one\nline two \\citep{smith2024}\nline three\n"
        assert citation_gate.extract_citekeys(text) == [(2, "smith2024")]

    def test_whitespace_including_newline_between_command_and_brace(self):
        text = "See \\citep\n{smith2024} for details.\n"
        assert citation_gate.extract_citekeys(text) == [(1, "smith2024")]

    def test_results_are_in_document_order_not_regex_pass_order(self):
        text = "[@later_pandoc]\nprose\n\\citep{earlier_latex}\nmore\n[@even_later]\n"
        assert citation_gate.extract_citekeys(text) == [
            (1, "later_pandoc"),
            (3, "earlier_latex"),
            (5, "even_later"),
        ]


class TestCodeAndVerbatimExclusion:
    def test_python_decorator_in_fenced_code_is_not_a_citation(self):
        text = "```python\n@dataclass\nclass Foo:\n    pass\n```\n"
        assert citation_gate.extract_citekeys(text) == []

    def test_inline_code_span_is_not_a_citation(self):
        assert citation_gate.extract_citekeys("use the `@override` annotation") == []
        assert citation_gate.extract_citekeys("run `npm install @scoped/pkg`") == []

    def test_whitespace_tolerance_does_not_bridge_a_blanked_verbatim_block(self):
        text = (
            "Refer to \\nocite\n\\begin{verbatim}\nanything\n\\end{verbatim}\n{\\bfseries note}\n"
        )
        assert citation_gate.extract_citekeys(text) == []

    def test_latex_verbatim_environment_is_not_scanned(self):
        text = "\\begin{verbatim}\n\\citep{fake_key}\n\\end{verbatim}\n"
        assert citation_gate.extract_citekeys(text) == []

    def test_real_citation_after_a_fenced_block_is_still_caught(self):
        text = "```python\n@dataclass\nclass Foo: pass\n```\nAs shown in [@smith2024].\n"
        assert citation_gate.extract_citekeys(text) == [(5, "smith2024")]

    def test_tilde_fenced_code_is_not_a_citation(self):
        text = "~~~python\n@dataclass\nclass Foo:\n    pass\n~~~\n"
        assert citation_gate.extract_citekeys(text) == []

    def test_stray_fence_marker_in_prose_does_not_shift_pairing(self):
        text = (
            "A fence opens with three backticks (```) on its own line.\n"
            "Grounded claim [@smith2024].\n"
            "```python\n"
            "@dataclass\n"
            "class Foo: pass\n"
            "```\n"
        )
        assert citation_gate.extract_citekeys(text) == [(2, "smith2024")]

    def test_inline_triple_backtick_span_is_not_a_fence_opener(self):
        text = "``` bash -c ``` runs a command.\nGrounded claim [@smith2024].\n"
        assert citation_gate.extract_citekeys(text) == [(2, "smith2024")]

    def test_tab_indented_marker_is_not_a_fence(self):
        text = "\t```\nGrounded claim [@smith2024].\n"
        assert citation_gate.extract_citekeys(text) == [(2, "smith2024")]

    def test_indented_marker_is_not_a_fence(self):
        text = "    ```\nGrounded claim [@smith2024].\n"
        assert citation_gate.extract_citekeys(text) == [(2, "smith2024")]

    def test_an_unclosed_fence_is_prose_as_pandoc_reads_it(self):
        text = "```python\n@dataclass\nclass Foo: pass\n\nSee [@fabricated_2026].\n"
        assert citation_gate.extract_citekeys(text) == [(2, "dataclass"), (5, "fabricated_2026")]


class TestFragments:
    def test_a_fragment_indented_under_its_lost_list_item_still_cites(self):
        assert citation_gate.extract_citekeys_from_line("    continued [@smith2024]") == [
            "smith2024"
        ]

    @pytest.mark.parametrize("space", ["\u3000", "\u00a0", "\u2028"])
    def test_a_fragment_keeps_a_leading_space_pandoc_does_not_strip(self, space):
        text = f"{space}~~~\n@{OVERVIEW}\n~~~"
        assert citation_gate.extract_citekeys_from_line(text) == [OVERVIEW]

    def test_a_fragment_keeps_latex_rules_when_asked(self):
        line = "The `twin' view \\citep{smith2024} is `neat'."
        assert citation_gate.extract_citekeys_from_line(line, latex=True) == ["smith2024"]


class TestLatexBlanking:
    def test_double_backtick_quotes_do_not_eat_a_citation(self):
        text = "The ``digital twin'' approach \\citep{fabricated2024} extends the ``model'' view.\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [(1, "fabricated2024")]

    def test_single_backtick_quotes_do_not_eat_a_citation(self):
        text = "The `digital twin' approach \\citep{smith2024} is `neat'.\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [(1, "smith2024")]

    def test_fence_blanking_is_off_in_latex_mode(self):
        text = "He said ```why''' twice.\nStill cited \\citep{smith2024}.\nAnd ```again'''.\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [(2, "smith2024")]

    def test_latex_verbatim_is_still_blanked_in_latex_mode(self):
        text = "\\begin{verbatim}\n\\citep{fake_key}\n\\end{verbatim}\n"
        assert citation_gate.extract_citekeys(text, latex=True) == []

    def test_markdown_mode_is_the_default_and_unchanged(self):
        assert citation_gate.extract_citekeys("use the `@override` annotation") == []

    def test_check_document_gates_a_tex_draft_through_latex_quoting(self, tmp_path):
        draft = tmp_path / "chapter.tex"
        draft.write_text(
            "The ``digital twin'' approach \\citep{fabricated2024} extends the ``model'' view.\n",
            encoding="utf-8",
        )
        result = citation_gate.check_document(draft, {"real2024"})
        assert result.total_citations == 1
        assert result.unknown == [(1, "fabricated2024")]

    def test_check_document_md_still_blanks_inline_code(self, tmp_path):
        draft = tmp_path / "chapter.md"
        draft.write_text("use the `@override` annotation\n", encoding="utf-8")
        result = citation_gate.check_document(draft, set())
        assert result.ok and result.total_citations == 0


class TestLatexCommentsAndVerb:
    def test_a_commented_out_citation_is_not_a_citation(self):
        assert citation_gate.extract_citekeys("% \\cite{commented}\n", latex=True) == []

    def test_a_comment_after_real_prose_on_the_same_line(self):
        text = "Cited \\citep{real2024}.  % was \\citep{dropped2024}\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [(1, "real2024")]

    def test_a_comment_ends_at_the_line_it_is_on(self):
        text = "% \\cite{commented}\nStill cited \\citep{real2024}.\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [(2, "real2024")]

    def test_a_commented_pandoc_key_is_inert_too(self):
        assert citation_gate.extract_citekeys("% see @commented2024\n", latex=True) == []

    def test_an_escaped_percent_does_not_start_a_comment(self):
        text = "\\citep[see 5\\% of]{real2024} and \\citep{second2024}\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [
            (1, "real2024"),
            (1, "second2024"),
        ]

    def test_a_percent_after_a_line_break_is_a_comment(self):
        assert citation_gate.extract_citekeys("Row \\\\% \\cite{dead}\n", latex=True) == []

    def test_a_literal_percent_after_a_line_break_still_escapes(self):
        text = "Row \\\\\\% \\citep{real2024}\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [(1, "real2024")]

    def test_verb_content_is_inert(self):
        assert citation_gate.extract_citekeys("\\verb|\\cite{x}|\n", latex=True) == []

    def test_verb_takes_an_arbitrary_delimiter(self):
        assert citation_gate.extract_citekeys("\\verb+\\cite{x}+\n", latex=True) == []

    def test_the_starred_verb_is_recognized(self):
        assert citation_gate.extract_citekeys("\\verb*|\\cite{x}|\n", latex=True) == []

    def test_verb_with_a_star_delimiter(self):
        assert citation_gate.extract_citekeys("\\verb**\\cite{x}*\n", latex=True) == []

    def test_a_delimiter_is_never_a_letter(self):
        text = "\\verbatiminput{sample.tex} \\citep{fabricated2024}\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [(1, "fabricated2024")]

    def test_a_percent_inside_verb_does_not_comment_out_the_rest(self):
        text = "\\verb|50%| then \\citep{real2024}\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [(1, "real2024")]

    def test_a_verb_inside_a_comment_is_still_commented_out(self):
        assert citation_gate.extract_citekeys("% \\verb|x| \\cite{dead}\n", latex=True) == []

    def test_an_unclosed_verb_leaves_the_line_alone(self):
        text = "\\verb|unclosed \\citep{fabricated2024}\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [(1, "fabricated2024")]

    def test_markdown_mode_gains_no_comment_rule(self):
        assert citation_gate.extract_citekeys("50% done, see [@real2024]\n") == [(1, "real2024")]

    def test_a_run_of_unclosed_verbs_completes_fast(self):
        text = "".join(f"\\verb{chr(0x4E00 + i)}" for i in range(2000)) + " \\citep{real2024}"
        start = time.perf_counter()
        assert citation_gate.extract_citekeys(text, latex=True) == [(1, "real2024")]
        assert time.perf_counter() - start < 2.0

    def test_a_percent_inside_url_is_not_a_comment(self):
        text = "See \\url{http://x/a%20b} and \\citep{fabricated2024}\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [(1, "fabricated2024")]

    def test_a_percent_inside_href_is_not_a_comment(self):
        text = "See \\href{http://x/a%20b}{the page}, \\citep{fabricated2024}\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [(1, "fabricated2024")]

    def test_a_url_inside_a_comment_is_still_commented_out(self):
        text = "% \\url{http://x/a%20b} \\cite{dead}\n"
        assert citation_gate.extract_citekeys(text, latex=True) == []

    @pytest.mark.parametrize(
        "verbatim",
        [
            "\\lstinline|x % 2|",
            "\\lstinline!a % b!",
            "\\lstinline{a % b}",
            "\\lstinline[language=C]{a % {b}}",
            "\\lstinline[language=C]|a % b|",
            "\\mintinline{python}{a % b}",
            "\\mintinline[linenos]{python}|a % b|",
            "\\nolinkurl{http://x/a%20b}",
            "\\path{a%b}",
            "\\path|a%b|",
        ],
    )
    def test_a_percent_inside_a_verbatim_argument_is_not_a_comment(self, verbatim):
        text = f"Inline {verbatim} is odd \\citep{{{OVERVIEW}}}.\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [(1, OVERVIEW)]

    def test_a_cite_inside_a_verbatim_argument_is_reported_on_purpose(self):
        text = f"\\lstinline|\\cite{{{SYNC}}}| and \\mintinline{{latex}}{{\\cite{{{FACTORY}}}}}\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [(1, SYNC), (1, FACTORY)]

    @pytest.mark.parametrize(
        "text",
        [
            f"% \\lstinline|a| \\cite{{{OVERVIEW}}}\n",
            f"\\lstinline|a % \\cite{{{OVERVIEW}}}\n",
            f"\\lstinline{{a % \\cite{{{OVERVIEW}}}\n",
            f"\\mintinline{{python}} % \\cite{{{OVERVIEW}}}\n",
            f"\\pathology{{a%b}} \\cite{{{OVERVIEW}}}\n",
        ],
    )
    def test_a_comment_outside_a_closed_verbatim_argument_still_comments(self, text):
        assert citation_gate.extract_citekeys(text, latex=True) == []

    @pytest.mark.parametrize(
        "before",
        [
            "\\path\\foo 50\\%",
            "\\lstinline\\foo 50\\%",
            "\\mintinline{tex}\\foo 50\\%",
            "\\path (a) -- (b); 50\\%",
            "\\path[draw] (a) node {50\\%} (b);",
            "\\path(a)--(b); 50\\%",
        ],
    )
    def test_a_backslash_or_a_tikz_path_opens_no_verbatim_argument(self, before):
        text = f"{before} \\cite{{{OVERVIEW}}}\n"
        assert citation_gate.extract_citekeys(text, latex=True) == [(1, OVERVIEW)]

    def test_a_comment_on_a_tikz_path_line_is_still_a_comment(self):
        text = f"\\path[draw] (a) -- (b); % (see \\cite{{{OVERVIEW}}})\n"
        assert citation_gate.extract_citekeys(text, latex=True) == []

    @pytest.mark.timeout(20)
    @pytest.mark.parametrize(
        "opener", ["\\lstinline{", "\\lstinline|", "\\mintinline{a}{", "\\path{{"]
    )
    def test_a_run_of_unclosed_verbatim_arguments_completes_fast(self, opener):
        text = opener * 30_000 + f" \\citep{{{OVERVIEW}}}"
        assert (1, OVERVIEW) in citation_gate.extract_citekeys(text, latex=True)


class TestCheckDocument:
    def test_reports_unknown_with_correct_line_numbers(self, tmp_path):
        path = tmp_path / "draft.md"
        path.write_text("Line one [@known2024].\nLine two [@unknown2024].\n")
        result = citation_gate.check_document(path, citable={"known2024"})

        assert result.total_citations == 2
        assert result.unknown == [(2, "unknown2024")]
        assert result.ok is False

    def test_all_known_is_ok(self, tmp_path):
        path = tmp_path / "draft.md"
        path.write_text("[@a2024] and [@b2024]\n")
        result = citation_gate.check_document(path, citable={"a2024", "b2024"})
        assert result.ok is True
        assert result.total_citations == 2

    def test_a_ledger_key_that_is_only_a_prefix_fails(self, tmp_path):
        path = tmp_path / "draft.md"
        path.write_text("Claim [@smith:2020].\n")
        result = citation_gate.check_document(path, citable={"smith"})
        assert result.unknown == [(1, "smith:2020")]
        assert result.ok is False

    def test_no_citations_is_ok_with_zero_total(self, tmp_path):
        path = tmp_path / "draft.md"
        path.write_text("Just prose, no citations at all.\n")
        result = citation_gate.check_document(path, citable=set())
        assert result.ok is True
        assert result.total_citations == 0


class TestUnparsedRowsAreNotCitable:
    def test_check_text_records_the_status_of_an_unparsed_key(self, tmp_path):
        result = citation_gate.check_text(
            tmp_path / "d.md", "[@a2024] [@b2024]\n", {"a2024"}, {"b2024": "no_pdf"}
        )
        assert result.unknown == [(1, "b2024")]
        assert result.unparsed == {"b2024": "no_pdf"}


class TestBuildGate:
    def test_each_file_leaves_as_an_event_in_argument_order(self, isolated_config, emitted):
        con = ledger.connect()
        add_citable(con, "smith2024")
        con.close()
        good = content_draft(isolated_config, "good.md")
        good.write_text("[@smith2024]\n", encoding="utf-8")
        bad = content_draft(isolated_config, "bad.md")
        bad.write_text("x\n[@fabricated2024]\n", encoding="utf-8")

        payload = citation_gate.build_gate([str(good), str(bad)])

        assert payload["problem"] is None
        assert [event["file"] for event in emitted] == payload["files"]
        assert {event["kind"] for event in emitted} == {citation_gate.CHECKED}
        assert payload["files"] == [
            {
                "path": str(good),
                "ok": True,
                "citations": 1,
                "unknown": [],
                "outside": None,
                "said": "The one citation is in your corpus.",
            },
            {
                "path": str(bad),
                "ok": False,
                "citations": 1,
                "unknown": [{"line": 2, "citekey": "fabricated2024", "status": None}],
                "outside": None,
                "said": "The one citation is not a parsed paper in your corpus: fabricated2024",
            },
        ]
        assert citation_gate.gate_verdict(payload) == 1

    def test_an_unparsed_key_carries_its_status(self, isolated_config):
        con = ledger.connect()
        ledger.upsert_reference(con, make_reference(citekey="smith2024"))
        con.close()
        path = content_draft(isolated_config, "draft.md")
        path.write_text("[@smith2024]\n", encoding="utf-8")

        payload = citation_gate.build_gate([str(path)])

        assert payload["problem"].startswith("the ledger holds no parsed source")
        assert payload["files"][0]["unknown"] == [
            {"line": 1, "citekey": "smith2024", "status": "no_pdf"}
        ]

    def test_no_ledger_is_a_problem_and_a_note_not_a_refusal(self, isolated_config, emitted):
        path = content_draft(isolated_config, "draft.md")
        path.write_text("No citations.\n", encoding="utf-8")

        payload = citation_gate.build_gate([str(path)])

        assert payload["problem"].startswith("No ledger at")
        assert "\n" not in payload["problem"]
        (note,) = [event for event in emitted if event["kind"] == "notice"]
        assert note["channel"] == "note"
        assert note["text"] == (
            f"WARNING: {payload['problem']} Every citekey will be reported as unknown."
        )
        assert citation_gate.gate_verdict(payload) == 0

    def test_a_path_outside_content_is_a_failed_file(self, isolated_config, tmp_path):
        loose = tmp_path / "loose.md"
        loose.write_text("[@a_2024]\n", encoding="utf-8")

        (checked,) = citation_gate.build_gate([str(loose)])["files"]

        assert checked["ok"] is False
        assert checked["citations"] == 0
        assert "outside the content directory" in checked["outside"]

    def test_an_unreadable_ledger_raises_with_exit_3(self, isolated_config, emitted):
        con = ledger.connect()
        add_citable(con, "smith2024")
        con.close()
        damage_past_the_header(isolated_config.LEDGER_PATH)
        path = content_draft(isolated_config, "draft.md")
        path.write_text("[@smith2024]\n", encoding="utf-8")

        with pytest.raises(ledger.UnreadableLedger) as raised:
            citation_gate.build_gate([str(path)])

        assert raised.value.exit_code == ledger.EXIT_UNREADABLE
        assert emitted == []

    def test_a_ledger_needing_a_sync_raises_with_exit_3(self, isolated_config):
        isolated_config.CONTENT_DIR.mkdir(parents=True, exist_ok=True)
        raw = sqlite3.connect(isolated_config.LEDGER_PATH)
        raw.execute("CREATE TABLE items (citekey TEXT PRIMARY KEY)")
        raw.close()
        path = content_draft(isolated_config, "draft.md")
        path.write_text("x\n", encoding="utf-8")

        with pytest.raises(ledger.StaleLedger) as raised:
            citation_gate.build_gate([str(path)])

        assert raised.value.exit_code == ledger.EXIT_UNREADABLE

    def test_a_sqlite_error_is_raised_as_an_unreadable_ledger(self, isolated_config, monkeypatch):
        def broken(_con):
            raise sqlite3.OperationalError("disk I/O error")

        ledger.connect().close()
        monkeypatch.setattr(citation_gate, "citability", broken)
        path = content_draft(isolated_config, "draft.md")
        path.write_text("x\n", encoding="utf-8")

        with pytest.raises(ledger.UnreadableLedger, match="disk I/O error") as raised:
            citation_gate.build_gate([str(path)])

        assert raised.value.exit_code == ledger.EXIT_UNREADABLE

    def test_a_stale_table_that_cannot_be_read_is_exit_3_and_never_a_pass(self, isolated_config):
        con = ledger.connect()
        add_citable(con, "smith2024")
        con.execute("DROP TABLE stale_citekeys")
        con.commit()
        con.close()
        path = content_draft(isolated_config, "draft.md")
        path.write_text("[@smith2024]\n", encoding="utf-8")

        with pytest.raises(ledger.UnreadableLedger, match="stale_citekeys") as raised:
            citation_gate.build_gate([str(path)])

        assert raised.value.exit_code == ledger.EXIT_UNREADABLE

    def test_a_missing_file_refuses_before_any_file_is_checked(
        self, isolated_config, emitted, monkeypatch
    ):
        observed = []
        monkeypatch.setattr(citation_gate.gate_liveness, "observe", observed.append)
        good = content_draft(isolated_config, "good.md")
        good.write_text("No citations.\n", encoding="utf-8")
        missing = isolated_config.CONTENT_DIR / "missing.md"

        with pytest.raises(refusals.NotFound) as raised:
            citation_gate.build_gate([str(good), str(missing)])

        assert str(raised.value) == f"gate: no such file: {missing}"
        assert raised.value.exit_code == 2
        assert emitted == []
        assert observed == []

    def test_every_missing_file_is_named_in_argument_order(self, isolated_config, emitted):
        good = content_draft(isolated_config, "good.md")
        good.write_text("No citations.\n", encoding="utf-8")
        first = isolated_config.CONTENT_DIR / "first.md"
        second = isolated_config.CONTENT_DIR / "drafts" / "second.md"

        with pytest.raises(refusals.NotFound) as raised:
            citation_gate.build_gate([str(first), str(good), str(second)])

        assert str(raised.value) == f"gate: no such file: {first}\ngate: no such file: {second}"
        assert emitted == []

    def test_a_missing_file_outside_content_is_refused_as_missing(
        self, isolated_config, tmp_path, emitted
    ):
        nowhere = tmp_path / "nowhere.md"

        with pytest.raises(refusals.NotFound) as raised:
            citation_gate.build_gate([str(nowhere)])

        assert str(raised.value) == f"gate: no such file: {nowhere}"
        assert emitted == []

    def test_a_missing_file_is_refused_before_an_unreadable_ledger(self, isolated_config):
        ledger.connect().close()
        damage_past_the_header(isolated_config.LEDGER_PATH)
        missing = isolated_config.CONTENT_DIR / "missing.md"

        with pytest.raises(refusals.NotFound) as raised:
            citation_gate.build_gate([str(missing)])

        assert raised.value.exit_code == 2

    def test_a_directory_refuses_before_any_file_is_checked(
        self, isolated_config, emitted, monkeypatch
    ):
        observed = []
        monkeypatch.setattr(citation_gate.gate_liveness, "observe", observed.append)
        good = content_draft(isolated_config, "good.md")
        good.write_text("No citations.\n", encoding="utf-8")
        folder = isolated_config.CONTENT_DIR / "drafts"
        folder.mkdir()
        missing = isolated_config.CONTENT_DIR / "missing.md"

        with pytest.raises(refusals.NotFound) as raised:
            citation_gate.build_gate([str(good), str(folder), str(missing)])

        assert str(raised.value) == (
            f"gate: is a directory: {folder}\ngate: no such file: {missing}"
        )
        assert raised.value.exit_code == 2
        assert raised.value.envelope["verb"] == "draft gate"
        assert emitted == []
        assert observed == []

    def test_the_verdict_passes_only_when_every_file_does(self):
        def files(*oks):
            return {"problem": None, "files": [{"ok": ok} for ok in oks]}

        assert citation_gate.gate_verdict(files()) == 0
        assert citation_gate.gate_verdict(files(True, True)) == 0
        assert citation_gate.gate_verdict(files(True, False)) == 1
