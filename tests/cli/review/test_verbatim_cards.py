import json
import shlex

import pytest

from chitragupta.cli import review as review_main
from chitragupta.cli.review import _verbatim_render
from chitragupta.cli.review import verbatim as verbatim_cli
from chitragupta.cli.review import verbatim_cards as cards_cli
from chitragupta.core import config, review
from chitragupta.core.draft import dossier
from chitragupta.core.review import _units, _verbatim_cards, verbatim_cards, verbatim_check
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.core.review.test_verbatim_cards import (
    FACTORY,
    OVERVIEW,
    RESTATED,
    RUN,
    SYNC,
    WORDS,
    restated,
    written,
)
from tests.kits.review import accept_agenda_ids


TEXT = f"# Twins\n\nSome say {RUN}. [@{OVERVIEW}]\n\nThen {RESTATED} again.\n"


def two_runs(paper, name="d.md"):
    paper(OVERVIEW, RUN)
    paper(FACTORY, RESTATED)
    return written(TEXT, name)


def accept_flags(card):
    return " ".join(f"--accept {each}" for each in card["agenda_ids"])


class TestRegistration:
    def test_verbatim_cards_is_a_verb_not_an_aid(self):
        assert "verbatim-cards" not in review.AIDS
        assert "verbatim-cards" in review_main.VERBS


class TestTheVerb:
    def test_the_json_is_the_core_payload_and_the_text_renders_it(
        self, isolated_config, paper, capsys
    ):
        draft = two_runs(paper)
        document = assert_same_dict("review verbatim-cards", [str(draft)], capsys)
        assert document["cards"] == verbatim_cards.build_verbatim_cards(draft)["cards"]
        assert document["verb"] == "review verbatim-cards"

    def test_the_entry_point_prints_every_card(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        assert review_main.main(["verbatim-cards", str(draft)]) == 0
        out = capsys.readouterr().out
        assert out.startswith(f"Verbatim cards for {draft}: 2 cards\n")
        assert out.count("\nline ") == 2

    def test_a_card_names_its_kind_paper_page_and_whether_the_paragraph_cites_it(
        self, isolated_config, paper, capsys
    ):
        draft = two_runs(paper)
        assert cards_cli.main([str(draft)]) == 0
        out = capsys.readouterr().out
        assert f"line 3 [open] copied: {OVERVIEW} p.1 (the paragraph cites it)" in out
        assert f"line 5 [open] copied: {FACTORY} p.1 (the paragraph does not cite it)" in out
        assert f"  draft:  {RUN}" in out
        assert "  source: the same words" in out

    def test_a_near_copy_prints_both_sides_and_a_page_range(self, isolated_config):
        card = {
            "line": 4,
            "state": "open",
            "kind": "near copy",
            "citekey": OVERVIEW,
            "page": 2,
            "end_page": 3,
            "cites_source": True,
            "cites_shown": True,
            "draft": [{"text": "one ", "mark": "none"}, {"text": "two", "mark": "changed"}],
            "source": [{"text": "one ", "mark": "none"}, {"text": "TWO", "mark": "changed"}],
            "also": [{"citekey": SYNC, "page": 5, "end_page": 5}],
            "agenda_ids": ["aaa"],
            "accepted_ids": [],
            "needs_refile": False,
        }
        lines = _verbatim_render.card_lines(card, "d.md")
        assert lines[0] == f"line 4 [open] near copy: {OVERVIEW} p.2-3 (the paragraph cites it)"
        assert lines[1:4] == ["  draft:  one two", "  source: one TWO", f"  also: {SYNC} p.5"]

    def test_a_restatement_with_no_known_source_text_says_so(self, isolated_config):
        card = {
            "line": 1,
            "state": "cited",
            "kind": "restated",
            "citekey": OVERVIEW,
            "page": 1,
            "end_page": 1,
            "cites_source": True,
            "cites_shown": True,
            "draft": [{"text": "words", "mark": "none"}],
            "source": None,
            "also": [],
            "agenda_ids": ["aaa"],
            "accepted_ids": [],
            "needs_refile": False,
        }
        assert "  source: its words are not known" in _verbatim_render.card_lines(card, "d.md")

    def test_an_empty_draft_prints_no_cards(self, isolated_config, paper, capsys):
        draft = written("# Twins\n\nNothing copied here.\n")
        assert cards_cli.main([str(draft)]) == 0
        assert "0 cards" in capsys.readouterr().out

    def test_a_digest_says_why_it_has_no_cards(self, isolated_config, capsys, monkeypatch):
        draft = written("# Twins\n\nCopied by design.\n")
        monkeypatch.setattr(_units, "resolve_standing", lambda _d: (None, "digest"))
        assert cards_cli.main([str(draft)]) == 0
        assert _verbatim_cards.DIGEST_NOTE in capsys.readouterr().out

    @pytest.mark.parametrize(
        ("passage", "cite", "where", "quote"),
        [
            (RUN, f" [@{OVERVIEW}]", "cites it", f'"{RUN}"'),
            (RUN.replace(" zenith", "\nzenith"), f" [@{OVERVIEW}]", "cites it", f'"{RUN}"'),
            (RUN, "", "does not cite it", "add the citation first"),
            (
                RUN,
                f" [@{SYNC}]",
                "cites another paper the passage matches",
                "add the citation first",
            ),
            (f'"{RUN}"', "", "does not cite it", "already in quotation marks"),
            (RUN.replace(" zenith", " * zenith"), f" [@{OVERVIEW}]", "cites it", None),
        ],
    )
    def test_a_copied_card_prints_its_quotation_or_why_not(
        self, isolated_config, paper, capsys, passage, cite, where, quote
    ):
        paper(OVERVIEW, f"{RUN} longer")
        paper(SYNC, RUN[RUN.index("bexo") :])
        assert cards_cli.main([str(written(f"Some say {passage}{cite}.\n"))]) == 0
        lines = capsys.readouterr().out.splitlines()
        assert f"line 1 [open] copied: {OVERVIEW} p.1 (the paragraph {where})" in lines
        said = [line for line in lines if line.startswith("  quote it: ")]
        assert said == ([] if quote is None else [f"  quote it: {quote}"])

    def test_an_accepted_card_offers_no_quotation(self, isolated_config, paper, capsys):
        paper(OVERVIEW, RUN)
        draft = written(f"Some say {RUN} [@{OVERVIEW}].\n")
        [card] = verbatim_cards.build_verbatim_cards(draft)["cards"]
        accept_agenda_ids(draft, card["agenda_ids"])
        assert cards_cli.main([str(draft)]) == 0
        assert "quote it" not in capsys.readouterr().out

    def test_a_near_copy_with_no_source_text_says_how_many_words_match(
        self, isolated_config, paper, capsys
    ):
        paper(OVERVIEW, " ".join(WORDS))
        changed = " ".join(WORDS).replace("iotara", "other")
        assert cards_cli.main([str(written(f"Some say {changed}.\n"))]) == 0
        assert "  source: 19 words match the source, in order\n" in capsys.readouterr().out

    def test_the_restatement_notes_and_changed_count_print(self, isolated_config, paper, capsys):
        paper(OVERVIEW, RUN)
        draft = written(TEXT)
        gone_words = "one two three four five six seven eight nine ten eleven twelve"
        gone = restated(TEXT, RESTATED, draft_text=gone_words, fragment=gone_words)
        report = {"min_run": 8, "gap": 1, "tiers_not_run": [], "findings": [gone]}
        path = review.report_path(draft, "verbatim", "json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report), encoding="utf-8")
        assert cards_cli.main([str(draft)]) == 0
        assert "1 filed restatement(s) no longer match the draft" in capsys.readouterr().out

    def test_a_missing_draft_exits_one(self, isolated_config, capsys):
        assert cards_cli.main([str(config.CONTENT_DIR / "nope.md"), "--json"]) == 1
        assert json.loads(capsys.readouterr().out)["refusal"]["reason"] == "not_found"

    def test_it_renders_from_its_payload(
        self, isolated_config, paper, tmp_path, monkeypatch, capsys
    ):
        draft = two_runs(paper)
        assert cards_cli.main([str(draft), "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert_renders_from_its_payload(cards_cli.render_text, payload, tmp_path, monkeypatch)


class TestTheAcceptCommand:
    def test_each_card_prints_its_accept_command(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        verbatim_check.build_verbatim_scan(draft, write=True, lexical=True)
        capsys.readouterr()
        assert cards_cli.main([str(draft), "--json"]) == 0
        first = json.loads(capsys.readouterr().out)["cards"][0]
        assert cards_cli.main([str(draft)]) == 0
        out = capsys.readouterr().out
        command = f"python -m chitragupta.review agenda {shlex.quote(str(draft))}"
        assert f"  accept: {command} {accept_flags(first)}" in out
        assert "  first:" not in out

    def test_one_flag_per_id(self, isolated_config, paper, capsys):
        paper(OVERVIEW, RUN)
        paper(SYNC, f"page one\f{RUN[RUN.index('delka') :]}")
        draft = written(f"Some say {RUN}.\n")
        [card] = verbatim_cards.build_verbatim_cards(draft)["cards"]
        assert len(card["agenda_ids"]) == 2
        assert cards_cli.main([str(draft)]) == 0
        assert capsys.readouterr().out.count("--accept ") == 2

    def test_the_lexical_command_comes_first_when_the_filed_report_lacks_an_id(
        self, isolated_config, paper, capsys
    ):
        draft = two_runs(paper)
        assert cards_cli.main([str(draft)]) == 0
        lines = capsys.readouterr().out.splitlines()
        command = f"python -m chitragupta.review verbatim scan {shlex.quote(str(draft))}"
        first = lines.index(f"  first: {command} --write --lexical")
        assert lines[first + 1].startswith("  accept: python -m chitragupta.review agenda ")

    def test_a_path_with_a_space_is_quoted_and_the_command_pastes_back(
        self, isolated_config, paper, capsys
    ):
        draft = two_runs(paper, "my draft.md")
        assert cards_cli.main([str(draft)]) == 0
        accept = next(
            line for line in capsys.readouterr().out.splitlines() if line.startswith("  accept:")
        )
        words = shlex.split(accept.removeprefix("  accept: "))
        assert words[:5] == ["python", "-m", "chitragupta.review", "agenda", str(draft)]
        assert shlex.quote(str(draft)) in accept

    def test_an_accepted_card_offers_unaccept_instead(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        verbatim_check.build_verbatim_scan(draft, write=True, lexical=True)
        [first, _] = verbatim_cards.build_verbatim_cards(draft)["cards"]
        agenda_cli = review_main.AIDS["agenda"][0]
        assert agenda_cli.main([str(draft), "--accept", first["agenda_ids"][0]]) in (0, None)
        capsys.readouterr()
        assert cards_cli.main([str(draft)]) == 0
        out = capsys.readouterr().out
        assert "line 3 [accepted] copied:" in out
        command = f"python -m chitragupta.review agenda {shlex.quote(str(draft))}"
        assert f"  unaccept: {command} --unaccept {first['agenda_ids'][0]}" in out


class TestLine:
    def test_line_prints_only_the_block_holding_it(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        assert verbatim_cli.main(["scan", str(draft), "--line", "5"]) == 0
        out = capsys.readouterr().out
        assert f"line 5 [open] copied: {FACTORY} p.1" in out
        assert "line 3 [" not in out
        assert f"{RUN}\n" in out

    def test_a_line_inside_a_wrapped_block_finds_the_card(self, isolated_config, paper, capsys):
        paper(OVERVIEW, RUN)
        head, tail = RUN.split(" ")[:6], RUN.split(" ")[6:]
        draft = written(f"# Twins\n\nSome say {' '.join(head)}\n{' '.join(tail)}. [@{OVERVIEW}]\n")
        assert verbatim_cli.main(["scan", str(draft), "--line", "4"]) == 0
        assert f"copied: {OVERVIEW}" in capsys.readouterr().out

    def test_an_unflagged_line_says_so(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        assert verbatim_cli.main(["scan", str(draft), "--line", "1"]) == 0
        assert capsys.readouterr().out.endswith("No verbatim finding on line 1.\n")

    def test_a_digest_prints_its_note_and_no_card(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        dossier.init(draft, "digest")
        document = assert_same_dict("review verbatim scan", [str(draft), "--line", "3"], capsys)
        assert (document["cards"], document["note"]) == ([], _verbatim_cards.DIGEST_NOTE)
        assert verbatim_cli.main(["scan", str(draft), "--line", "3"]) == 0
        out = capsys.readouterr().out
        assert out.endswith(f"{_verbatim_cards.DIGEST_NOTE}\n")
        assert "line 3 [" not in out

    def test_a_line_past_the_end_says_so(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        assert verbatim_cli.main(["scan", str(draft), "--line", "40"]) == 0
        assert capsys.readouterr().out.endswith("No verbatim finding on line 40.\n")

    def test_the_cards_follow_the_normal_output(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        assert verbatim_cli.main(["scan", str(draft), "--line", "5"]) == 0
        out = capsys.readouterr().out
        assert out.index("pdf p.1") < out.index("line 5 [open]")

    def test_line_cards_are_not_filed(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        argv = ["scan", str(draft), "--write", "--formats", "md", "--line", "5"]
        assert verbatim_cli.main(argv) == 0
        assert "line 5 [open] copied:" in capsys.readouterr().out
        filed = json.loads(review.report_path(draft, "verbatim", "json").read_text("utf-8"))
        assert "cards" not in filed and "line" not in filed
        assert "--line" not in filed["command"]

    def test_a_written_scan_needs_no_lexical_re_file_first(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        argv = ["scan", str(draft), "--write", "--formats", "md", "--line", "5"]
        assert verbatim_cli.main(argv) == 0
        assert "  first:" not in capsys.readouterr().out

    def test_an_unwritten_scan_says_to_re_file_first(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        assert verbatim_cli.main(["scan", str(draft), "--line", "5"]) == 0
        assert "  first: python -m chitragupta.review verbatim scan" in capsys.readouterr().out

    def test_line_works_with_the_lexical_re_file(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        argv = ["scan", str(draft), "--write", "--lexical", "--line", "3"]
        assert verbatim_cli.main(argv) == 0
        assert f"line 3 [open] copied: {OVERVIEW}" in capsys.readouterr().out

    def test_json_carries_the_cards_and_the_line(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        assert verbatim_cli.main(["scan", str(draft), "--line", "5", "--json"]) == 0
        document = json.loads(capsys.readouterr().out)
        assert [card["line"] for card in document["cards"]] == [5]
        assert document["line"] == 5

    def test_the_text_renders_from_the_printed_document(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        assert_same_dict("review verbatim scan", [str(draft), "--line", "5"], capsys)

    def test_an_empty_block_renders_from_the_printed_document(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        document = assert_same_dict("review verbatim scan", [str(draft), "--line", "1"], capsys)
        assert document["cards"] == []

    def test_a_scan_without_line_has_neither_key(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        assert verbatim_cli.main(["scan", str(draft), "--json"]) == 0
        document = json.loads(capsys.readouterr().out)
        assert "cards" not in document and "line" not in document

    def test_a_line_below_one_is_a_usage_error(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        with pytest.raises(SystemExit) as stopped:
            verbatim_cli.main(["scan", str(draft), "--line", "0"])
        assert stopped.value.code == 2


class TestLineBeyondTheLimit:
    def test_a_line_the_limit_dropped_still_prints_its_card(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        argv = ["scan", str(draft), "--limit", "1", "--line", "3", "--json"]
        assert verbatim_cli.main(argv) == 0
        document = json.loads(capsys.readouterr().out)
        assert [card["line"] for card in document["cards"]] == [3]
        assert document["limit"] == 1
        assert [finding["line"] for finding in document["findings"]] == [5]

    def test_the_text_does_not_claim_the_line_is_clean(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        assert verbatim_cli.main(["scan", str(draft), "--limit", "1", "--line", "3"]) == 0
        out = capsys.readouterr().out
        assert "No verbatim finding" not in out
        assert f"line 3 [open] copied: {OVERVIEW}" in out

    def test_under_write_the_filed_report_lacks_it_so_the_lexical_command_comes_first(
        self, isolated_config, paper, capsys
    ):
        draft = two_runs(paper)
        argv = ["scan", str(draft), "--write", "--formats", "md", "--limit", "1", "--line", "3"]
        assert verbatim_cli.main(argv) == 0
        out = capsys.readouterr().out
        assert "  first: python -m chitragupta.review verbatim scan" in out
        filed = json.loads(review.report_path(draft, "verbatim", "json").read_text("utf-8"))
        assert [finding["line"] for finding in filed["findings"]] == [5]
        assert filed["limit"] == 1
        assert "cards" not in filed


class TestLineEdges:
    def test_a_blank_line_says_so(self, isolated_config, paper, capsys):
        draft = two_runs(paper)
        assert verbatim_cli.main(["scan", str(draft), "--line", "2"]) == 0
        assert capsys.readouterr().out.endswith("No verbatim finding on line 2.\n")

    def test_the_same_words_twice_in_a_section_are_two_cards_one_accept(
        self, isolated_config, paper, capsys
    ):
        paper(OVERVIEW, RUN)
        draft = written(f"# Twins\n\nSome say {RUN}.\n\nOthers say {RUN}.\n")
        verbatim_check.build_verbatim_scan(draft, write=True, lexical=True)
        first, second = verbatim_cards.build_verbatim_cards(draft)["cards"]
        assert first["agenda_ids"] == second["agenda_ids"]
        for line, other in ((3, 5), (5, 3)):
            assert verbatim_cli.main(["scan", str(draft), "--line", str(line)]) == 0
            out = capsys.readouterr().out
            assert out.count("\nline ") + out.startswith("line ") == 1
            assert f"line {line} [open]" in out and f"line {other} [" not in out
        agenda_cli = review_main.AIDS["agenda"][0]
        agenda_cli.main([str(draft), "--accept", first["agenda_ids"][0]])
        capsys.readouterr()
        assert cards_cli.main([str(draft)]) == 0
        out = capsys.readouterr().out
        assert "line 3 [accepted]" in out and "line 5 [accepted]" in out
