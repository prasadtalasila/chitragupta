from chitragupta.core.draft import style_tables
from tests.kits.draft import draft_with


TABLE = "| Starting point | Core idea |\n|---|---|\n| DTaaS | One platform |\n"
CAPTION = ": Where to start when building a first twin.\n<!-- table: start-here -->\n"


def rules(findings: list[dict]) -> list[str]:
    return [finding["rule"] for finding in findings]


class TestNoCaption:
    def test_a_bare_pipe_table_is_reported(self, tmp_path):
        found = style_tables.findings(draft_with(f"# S\n\n{TABLE}", tmp_path))
        assert rules(found) == ["chitragupta.TableNoCaption"]
        assert found[0]["line"] == 3

    def test_a_captioned_marked_table_is_not(self, tmp_path):
        body = f"# S\n\nAs <!-- tableref: start-here --> shows.\n\n{TABLE}\n{CAPTION}"
        assert style_tables.findings(draft_with(body, tmp_path)) == []

    def test_a_draft_with_no_table_reports_nothing(self, tmp_path):
        assert style_tables.findings(draft_with("# S\n\nJust prose.\n", tmp_path)) == []

    def test_a_bare_table_above_a_captioned_one_is_still_reported(self, tmp_path):
        body = f"# S\n\n{TABLE}\nAs <!-- tableref: start-here --> shows.\n\n{TABLE}\n{CAPTION}"
        found = style_tables.findings(draft_with(body, tmp_path))
        assert rules(found) == ["chitragupta.TableNoCaption"]
        assert found[0]["match"] == "| Starting point | Core idea |"


class TestFencedExamplesAreNotTables:
    def test_a_fenced_table_example_reports_nothing(self, tmp_path):
        body = f"# S\n\nLike this:\n\n```markdown\n{TABLE}```\n"
        assert style_tables.findings(draft_with(body, tmp_path)) == []

    def test_a_real_table_after_a_fenced_one_still_reports_at_its_own_line(self, tmp_path):
        body = f"# S\n\n```markdown\n{TABLE}```\n\n{TABLE}"
        found = style_tables.findings(draft_with(body, tmp_path))
        assert rules(found) == ["chitragupta.TableNoCaption"]
        assert found[0]["line"] == 9  # blanking preserves every line number


class TestNoId:
    def test_a_caption_without_a_marker_is_a_different_finding(self, tmp_path):
        body = f"# S\n\n{TABLE}\n: Where to start.\n"
        found = style_tables.findings(draft_with(body, tmp_path))
        assert rules(found) == ["chitragupta.TableNoId"]


class TestIds:
    def test_two_tables_claiming_one_id(self, tmp_path):
        body = (
            "# S\n\nAs <!-- tableref: start-here --> shows.\n\n"
            f"{TABLE}\n{CAPTION}\n{TABLE}\n{CAPTION}"
        )
        assert "chitragupta.TableDuplicateId" in rules(
            style_tables.findings(draft_with(body, tmp_path))
        )

    def test_an_id_that_is_not_kebab_case(self, tmp_path):
        body = (
            "# S\n\nAs <!-- tableref: Start Here --> shows.\n\n"
            f"{TABLE}\n: C.\n<!-- table: Start_Here -->\n"
        )
        assert "chitragupta.TableMalformedId" in rules(
            style_tables.findings(draft_with(body, tmp_path))
        )

    def test_a_reference_to_an_id_no_table_declares(self, tmp_path):
        body = (
            "# S\n\nAs <!-- tableref: ghost --> shows, and "
            f"<!-- tableref: start-here --> too.\n\n{TABLE}\n{CAPTION}"
        )
        found = style_tables.findings(draft_with(body, tmp_path))
        assert rules(found) == ["chitragupta.TableUnknownRef"]
        assert found[0]["match"] == "ghost"


class TestUnreferenced:
    def test_a_table_no_sentence_points_at(self, tmp_path):
        body = f"# S\n\nProse that never mentions it.\n\n{TABLE}\n{CAPTION}"
        found = style_tables.findings(draft_with(body, tmp_path))
        assert rules(found) == ["chitragupta.TableUnreferenced"]
        assert found[0]["match"] == "start-here"
        assert "explain" in found[0]["message"]


class TestReferencedOutsideItsSection:
    def test_the_only_reference_sits_in_another_section(self, tmp_path):
        body = f"## One\n\nAs <!-- tableref: start-here --> shows.\n\n## Two\n\n{TABLE}\n{CAPTION}"
        found = style_tables.findings(draft_with(body, tmp_path))
        assert rules(found) == ["chitragupta.TableRefOutsideSection"]

    def test_a_reference_in_the_same_section_is_clean(self, tmp_path):
        body = (
            "## One\n\nProse.\n\n## Two\n\nAs <!-- tableref: start-here --> shows.\n\n"
            f"{TABLE}\n{CAPTION}"
        )
        assert style_tables.findings(draft_with(body, tmp_path)) == []

    def test_a_draft_with_no_headings_at_all_has_one_section(self, tmp_path):
        body = f"As <!-- tableref: start-here --> shows.\n\n{TABLE}\n{CAPTION}"
        assert style_tables.findings(draft_with(body, tmp_path)) == []


class TestFindingShape:
    def test_every_finding_carries_what_the_report_prints(self, tmp_path):
        found = style_tables.findings(draft_with(f"# S\n\n{TABLE}", tmp_path))
        assert set(found[0]) == {"rule", "match", "line", "message", "severity", "count", "repair"}
        assert found[0]["count"] == 1
        assert found[0]["severity"] == "suggestion"

    def test_a_latex_fragment_is_left_to_its_own_numbering(self, tmp_path):
        fragment = tmp_path / "chapter.tex"
        fragment.write_text(
            "\\begin{table}\n\\caption{X}\\label{tab:x}\n\\end{table}\n", encoding="utf-8"
        )
        assert style_tables.findings(fragment) == []


class TestMessagesCiteTheTablesFile:
    def test_every_cited_section_names_the_tables_file(self, tmp_path):
        body = f"# S\n\n{TABLE}\nProse.\n\n{TABLE}\n: No id here.\n\nProse.\n\n{TABLE}\n{CAPTION}"
        found = style_tables.findings(draft_with(body, tmp_path))
        assert set(rules(found)) == {
            "chitragupta.TableNoCaption",
            "chitragupta.TableNoId",
            "chitragupta.TableUnreferenced",
        }
        for finding in found:
            assert "(docs/writing-standards/tables.md §13)." in finding["message"], finding


class TestManyTablesReportTheSameAsFew:
    def test_every_bare_table_in_a_long_draft_is_still_reported_at_its_own_line(self, tmp_path):
        body = "# S\n\n" + "\n".join(f"{TABLE}\nParagraph {n}.\n" for n in range(20))
        found = style_tables.findings(draft_with(body, tmp_path))
        assert rules(found) == ["chitragupta.TableNoCaption"] * 20
        assert sorted(f["line"] for f in found) == [f["line"] for f in found]
        assert len({f["line"] for f in found}) == 20

    def test_the_last_table_is_still_bounded_by_the_end_of_the_document(self, tmp_path):
        body = f"# S\n\n{TABLE}\nAs <!-- tableref: start-here --> shows.\n\n{TABLE}\n{CAPTION}"
        found = style_tables.findings(draft_with(body, tmp_path))
        assert rules(found) == ["chitragupta.TableNoCaption"]


NUMBERS = "| Run | Score |\n|---|---|\n| A | 0.50 |\n| B | 1,200 |\n| C | 50% |\n"
NUMBERS_CAPTION = ": Scores per run.\n<!-- table: scores -->\n"


def numbered(sentence: str) -> str:
    return f"# S\n\n{sentence}\n\n{NUMBERS}\n{NUMBERS_CAPTION}"


class TestTableNumber:
    def test_a_number_absent_from_the_table_is_reported(self, tmp_path):
        body = numbered("In <!-- tableref: scores --> run A scored 0.7 overall.")
        found = style_tables.findings(draft_with(body, tmp_path))
        assert rules(found) == ["chitragupta.TableNumberAbsent"]
        assert (found[0]["match"], found[0]["line"], found[0]["repair"]) == ("0.7", 3, "review")

    def test_a_number_present_in_another_form_passes(self, tmp_path):
        body = numbered("In <!-- tableref: scores --> run A scored .5, B 1200 and C 50.")
        assert style_tables.findings(draft_with(body, tmp_path)) == []

    def test_a_sentence_without_a_tableref_is_not_checked(self, tmp_path):
        body = numbered("Run A scored 0.7 overall. See <!-- tableref: scores --> for more.")
        assert style_tables.findings(draft_with(body, tmp_path)) == []

    def test_years_and_section_numbers_in_the_sentence_are_ignored(self, tmp_path):
        body = numbered("Since 2019, §3 and [@key] note <!-- tableref: scores --> run A at 0.5.")
        assert style_tables.findings(draft_with(body, tmp_path)) == []

    def test_a_list_enumerator_is_not_a_stated_number(self, tmp_path):
        body = numbered("7) In <!-- tableref: scores --> run A scored 0.5.")
        assert style_tables.findings(draft_with(body, tmp_path)) == []

    def test_a_bulleted_enumerator_is_not_a_stated_number(self, tmp_path):
        body = numbered("- 3) In <!-- tableref: scores --> run A scored 0.5.")
        assert style_tables.findings(draft_with(body, tmp_path)) == []

    def test_a_footnote_marker_is_not_a_stated_number(self, tmp_path):
        body = numbered("In <!-- tableref: scores --> run A scored 0.5.[^2]")
        assert style_tables.findings(draft_with(body, tmp_path)) == []

    def test_a_number_after_an_enumerator_is_still_checked(self, tmp_path):
        body = numbered("7) In <!-- tableref: scores --> run A scored 0.7.")
        assert [f["match"] for f in style_tables.findings(draft_with(body, tmp_path))] == ["0.7"]


class TestTableCaptionInterprets:
    def test_an_interpreting_caption_is_reported(self, tmp_path):
        body = "# S\n\nSee <!-- tableref: scores -->.\n\n" + NUMBERS
        body += "\n: Run A clearly outperforms the rest.\n<!-- table: scores -->\n"
        found = style_tables.findings(draft_with(body, tmp_path))
        assert rules(found) == ["chitragupta.CaptionInterprets"]
        assert found[0]["match"].lower() == "clearly"

    def test_a_descriptive_caption_passes(self, tmp_path):
        body = f"# S\n\nSee <!-- tableref: scores -->.\n\n{NUMBERS}\n{NUMBERS_CAPTION}"
        assert style_tables.findings(draft_with(body, tmp_path)) == []

    def test_a_table_at_the_very_start_of_the_file_is_read(self, tmp_path):
        body = f"{NUMBERS}\n{NUMBERS_CAPTION}\nIn <!-- tableref: scores --> run A scored 0.5.\n"
        assert style_tables.findings(draft_with(body, tmp_path)) == []
