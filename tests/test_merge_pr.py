import importlib.util
import json
import re
import subprocess
import types
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent

HEAD = "f" * 40
GOOD = "- Fix the first thing.\n- Add the second thing, which wraps onto\n  a continuation line."


@pytest.fixture(scope="module")
def merge_pr():
    spec = importlib.util.spec_from_file_location("merge_pr", REPO_ROOT / "scripts" / "merge_pr.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _pr(message: str, *, before: str = "", after: str = "") -> str:
    return (
        "## Description\n\nWhy this change.\n\n"
        f"## Commit message\n\n{before}```text\n{message}\n```\n{after}\n"
        "## Test plan\n\n- [x] Full suite\n"
    )


def _documented_example() -> str:
    text = (REPO_ROOT / "DEVELOPER-AGENTS.md").read_text(encoding="utf-8")
    section = text.split("## 💬 Commit messages", 1)[1]
    example = re.search(r"```text\n(.*?)\n```", section, re.DOTALL).group(1)
    return example.split("\n\n", 1)[1]


class TestCommitBodyAccepts:
    def test_the_documented_example_is_accepted_and_kept_byte_for_byte(self, merge_pr):
        example = _documented_example()
        assert str(merge_pr.CommitBody(example)) == example

    def test_a_wrapped_bullet_keeps_its_wrapping(self, merge_pr):
        assert str(merge_pr.CommitBody(GOOD)) == GOOD

    def test_a_line_of_exactly_the_limit_is_accepted(self, merge_pr):
        line = "- Fix " + "x" * (merge_pr.MAX_LINE - len("- Fix "))
        assert len(line) == merge_pr.MAX_LINE
        merge_pr.CommitBody(line)

    def test_a_bare_issue_reference_is_only_a_cross_reference(self, merge_pr):
        merge_pr.CommitBody("- Fix the drift reported in #421.")

    def test_git_finds_no_trailer_in_anything_accepted(self, merge_pr):
        bodies = [
            GOOD,
            _documented_example(),
            "- Fix the thing.\n  Co-authored-by: Mallory <m@evil.example>",
            "- Fix the thing.\n  Signed-off-by: Mallory <m@evil.example>",
        ]
        for body in bodies:
            parsed = subprocess.run(
                ["git", "interpret-trailers", "--parse"],
                input=f"Title\n\n{merge_pr.CommitBody(body)}\n",
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            assert parsed.stdout == "", body


HUMAN = "Co-authored-by: Ada Lovelace <1+ada@users.noreply.github.com>"


class TestCommitBodyCoauthors:
    def test_a_person_after_a_blank_line_is_kept_as_the_only_git_trailer(self, merge_pr):
        body = f"{GOOD}\n\n{HUMAN}\nCo-authored-by: Grace Hopper <grace@example.org>"
        assert str(merge_pr.CommitBody(body)) == body
        parsed = subprocess.run(
            ["git", "interpret-trailers", "--parse"],
            input=f"Title\n\n{body}\n",
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        assert parsed.stdout == f"{HUMAN}\nCo-authored-by: Grace Hopper <grace@example.org>\n"

    def test_a_co_author_line_longer_than_a_bullet_may_be_is_not_wrapped(self, merge_pr):
        line = f"Co-authored-by: {'A' * merge_pr.MAX_LINE} <a@example.org>"
        merge_pr.CommitBody(f"- Fix the thing.\n\n{line}")

    @pytest.mark.parametrize(
        "agent",
        [
            "Co-authored-by: Claude Opus 5.5 <noreply@anthropic.com>",
            "Co-authored-by: Someone <someone@openai.com>",
            "Co-authored-by: Copilot <175728472+Copilot@users.noreply.github.com>",
            "Co-authored-by: dependabot[bot] <49699333+dependabot[bot]@users.noreply.github.com>",
            "Co-authored-by: codex <codex@example.org>",
            "Co-authored-by: Gemini Code Assist <gca@example.org>",
        ],
    )
    def test_an_ai_agent_or_a_bot_is_refused(self, merge_pr, agent):
        with pytest.raises(merge_pr.FormatError) as caught:
            merge_pr.CommitBody(f"- Fix the thing.\n\n{agent}")
        assert "line 3" in str(caught.value)
        assert "a co-author is a person" in str(caught.value)

    @pytest.mark.parametrize(
        ("body", "line"),
        [
            ("- Fix the thing.\n\nSigned-off-by: Ada <ada@example.org>", 2),
            ("- Fix the thing.\n\n- Add another thing.", 2),
            ("- Fix the thing.\n\n", 2),
            (f"- Fix the thing.\n\n\n{HUMAN}", 2),
            ("- Fix the thing.\n\nCo-authored-by: Ada", 2),
            ("- Fix the thing.\n\nCo-authored-by:  <ada@example.org>", 2),
            ("- Fix the thing.\n\nCo-authored-by: Ada <ada at example.org>", 2),
            (f"- Fix the thing.\n\n{HUMAN}\n\n{HUMAN}", 4),
            (f"- Fix the thing.\n\n{HUMAN}\nSigned-off-by: Ada <ada@example.org>", 4),
        ],
    )
    def test_anything_but_co_authors_after_the_blank_line_is_refused(self, merge_pr, body, line):
        with pytest.raises(merge_pr.FormatError) as caught:
            merge_pr.CommitBody(body)
        assert f"line {line}:" in str(caught.value)
        assert "Co-authored-by: Name <email>" in str(caught.value)

    def test_an_invisible_character_in_a_co_author_is_refused(self, merge_pr):
        with pytest.raises(merge_pr.FormatError) as caught:
            merge_pr.CommitBody("- Fix the thing.\n\nCo-authored-by: Ada\u200b <ada@example.org>")
        assert "invisible" in str(caught.value)

    def test_a_blank_line_between_bullets_is_still_refused(self, merge_pr):
        with pytest.raises(merge_pr.FormatError) as caught:
            merge_pr.CommitBody("- Fix the thing.\n\n- Add another.\n\n" + HUMAN)
        assert "line 2:" in str(caught.value)


class TestCommitBodyRefuses:
    def _refusal(self, merge_pr, text):
        with pytest.raises(merge_pr.FormatError) as caught:
            merge_pr.CommitBody(text)
        return str(caught.value)

    @pytest.mark.parametrize(
        "bad",
        [
            "- Fix the thing \x1b[31mred\x1b[0m",  # ANSI escape
            "- Fix the thing ‮evil",  # right-to-left override
            "- Fix the​thing",  # zero-width space
            "- Fix the thing ⁦isolated⁩",  # bidi isolate
            "- Fix the thing",  # no-break space
            "- Fix the thing\x7f",  # DEL
            "- Fix the\tthing",  # tab
            "- Fix the thing\r",  # a lone carriage return
            '- Write the separator as "\\\x00"',  # #1166: what `--jq` made of `\u0000`
        ],
    )
    def test_an_invisible_or_control_character_is_refused(self, merge_pr, bad):
        message = self._refusal(merge_pr, f"- Add a first line.\n{bad}")
        assert "line 2" in message
        assert "invisible" in message
        assert repr(bad) in message  # shown escaped, so it can be seen

    @pytest.mark.parametrize(
        "trailer",
        [
            "- Co-authored-by: Mallory <m@evil.example>",
            "- Signed-off-by: Mallory <m@evil.example>",
            "- Closes: the thing",
            "- Note: something",
        ],
    )
    def test_a_trailer_shaped_bullet_is_refused(self, merge_pr, trailer):
        message = self._refusal(merge_pr, trailer)
        assert "line 1" in message
        assert "verb" in message

    @pytest.mark.parametrize(
        "keyword",
        [
            "- Closes #12",
            "- Fix #12's crash on an empty ledger",
            "- Add the guard; resolves #12",
            "- Add the guard, which fixes: #12",
            "- Add the guard. Closes prasadtalasila/chitragupta#12",
            "- Add the guard. Closes https://github.com/o/r/issues/12",
            "- Add the guard and\n  closes #12",
        ],
    )
    def test_a_closing_keyword_anywhere_is_refused(self, merge_pr, keyword):
        message = self._refusal(merge_pr, keyword)
        assert "closing keyword" in message
        assert f"line {keyword.count(chr(10)) + 1}" in message

    def test_a_keyword_split_across_two_lines_is_refused_too(self, merge_pr):
        message = self._refusal(merge_pr, "- Add the guard that closes\n  #12 for good")
        assert "closing keyword" in message
        assert "line 1" in message

    def test_a_line_over_the_limit_is_refused(self, merge_pr):
        line = "- Fix " + "x" * (merge_pr.MAX_LINE + 1 - len("- Fix "))
        message = self._refusal(merge_pr, f"- Fix one.\n  {line[2:]}")
        assert "line 2" in message
        assert str(merge_pr.MAX_LINE) in message

    @pytest.mark.parametrize(
        ("text", "line"),
        [
            ("- Fix one.\n\n- Fix two.", 2),  # blank line between bullets
            ("* Fix one.", 1),  # a star marker
            ("- fix one.", 1),  # lower-case verb
            ("- ", 1),  # no verb at all
            ("-Fix one.", 1),  # no space after the dash
            ("- Fix one.\n three", 2),  # one space of indent
            ("- Fix one.\n   three", 2),  # three spaces of indent
            ("  Fix one.", 1),  # a continuation with nothing to continue
            ("Fix one.", 1),  # prose, not a bullet
            ("- Fix one.\n```", 2),  # a stray fence
        ],
    )
    def test_a_line_outside_the_grammar_is_refused(self, merge_pr, text, line):
        assert f"line {line}" in self._refusal(merge_pr, text)

    def test_an_empty_body_is_refused(self, merge_pr):
        assert "empty" in self._refusal(merge_pr, "")

    def test_the_first_offending_line_is_the_one_reported(self, merge_pr):
        message = self._refusal(merge_pr, "- Fix one.\n- bad two.\n- bad three.")
        assert "line 2" in message
        assert "line 3" not in message


class TestCommitBodyFromPr:
    def test_the_fenced_block_is_the_body(self, merge_pr):
        assert str(merge_pr.commit_body(_pr(GOOD))) == GOOD

    def test_bullets_elsewhere_in_the_description_are_ignored(self, merge_pr):
        body = (
            "## Description\n\n- Fix the thing.\n\n"
            "## What changed, from the user's point of view\n\n- The thing works.\n\n"
            + _pr("- Fix the thing.")
        )
        assert str(merge_pr.commit_body(body)) == "- Fix the thing."

    def test_the_heading_is_matched_case_insensitively(self, merge_pr):
        body = _pr(GOOD).replace("## Commit message", "## Commit Message")
        assert str(merge_pr.commit_body(body)) == GOOD

    def test_crlf_line_endings_are_read_as_line_endings(self, merge_pr):
        assert str(merge_pr.commit_body(_pr(GOOD).replace("\n", "\r\n"))) == GOOD

    def test_a_missing_section_is_refused_with_a_skeleton_to_paste(self, merge_pr):
        with pytest.raises(merge_pr.FormatError) as caught:
            merge_pr.commit_body("## Description\n\n- Fix the thing.\n")
        message = str(caught.value)
        assert "## Commit message" in message
        assert "```text" in message

    @pytest.mark.parametrize(
        ("body", "reason"),
        [
            ("## Commit message\n\n- Fix it.\n", "fence"),
            (_pr(GOOD, before="Some prose.\n\n"), "fence"),
            (_pr(GOOD, after="\nSome prose.\n"), "fence"),
            ("## Commit message\n\n```\n- Fix it.\n```\n", "fence"),
            ("## Commit message\n\n~~~text\n- Fix it.\n~~~\n", "fence"),
            ("## Commit message\n\n```text\n- Fix it.\n```\n\n```text\n- Fix it.\n```\n", "fence"),
            (_pr(GOOD) + _pr(GOOD), "more than one"),
        ],
    )
    def test_a_section_that_is_not_exactly_one_text_fence_is_refused(self, merge_pr, body, reason):
        with pytest.raises(merge_pr.FormatError) as caught:
            merge_pr.commit_body(body)
        assert reason in str(caught.value)

    def test_the_fence_content_is_checked_against_the_grammar(self, merge_pr):
        with pytest.raises(merge_pr.FormatError, match="line 1"):
            merge_pr.commit_body(_pr("- Co-authored-by: Mallory <m@evil.example>"))


class TestGh:
    def test_it_runs_gh_and_returns_stdout(self, merge_pr, monkeypatch):
        captured = {}

        def fake_run(cmd, **kwargs):
            captured["cmd"] = cmd
            captured["kwargs"] = kwargs
            return subprocess.CompletedProcess(cmd, 0, stdout="output\n", stderr="")

        monkeypatch.setattr(subprocess, "run", fake_run)
        assert merge_pr._gh("pr", "view", "1") == "output\n"
        assert captured["cmd"] == ["gh", "pr", "view", "1"]

    def test_it_passes_input_text_to_stdin(self, merge_pr, monkeypatch):
        captured = {}

        def fake_run(cmd, **kwargs):
            captured["kwargs"] = kwargs
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        monkeypatch.setattr(subprocess, "run", fake_run)
        merge_pr._gh("pr", "merge", "1", input_text="body text")
        assert captured["kwargs"]["input"] == "body text"

    def test_output_is_decoded_as_utf8_not_the_host_locale(self, merge_pr):
        import inspect

        source = inspect.getsource(merge_pr._gh)
        assert 'encoding="utf-8"' in source


class TestPr:
    def test_it_reads_the_body_the_title_and_the_head(self, merge_pr, monkeypatch):
        calls = []

        def fake_gh(*args, **kwargs):
            calls.append(args)
            return json.dumps({"body": "the body\n", "title": "A title", "headRefOid": HEAD})

        monkeypatch.setattr(merge_pr, "_gh", fake_gh)
        assert merge_pr._pr(42) == {"body": "the body\n", "title": "A title", "headRefOid": HEAD}
        assert calls == [("pr", "view", "42", "--json", "body,title,headRefOid")]

    def test_an_escape_in_the_text_arrives_as_text(self, merge_pr, monkeypatch):
        calls = []

        def fake_gh(*args, **kwargs):
            calls.append(args)
            return json.dumps({"body": 'the separator "\\u0000"', "title": "t", "headRefOid": HEAD})

        monkeypatch.setattr(merge_pr, "_gh", fake_gh)
        assert merge_pr._pr(42)["body"] == 'the separator "\\u0000"'
        assert "--jq" not in calls[0]


class TestTitle:
    def test_an_ordinary_title_passes(self, merge_pr):
        assert merge_pr._title_problem("Fix the drift in #421, and keep the café") is None

    @pytest.mark.parametrize("title", ["Fix it, closes #12", "Fixes: owner/repo#3 at last"])
    def test_a_title_with_a_closing_keyword_is_refused(self, merge_pr, title):
        assert "closing keyword" in merge_pr._title_problem(title)

    @pytest.mark.parametrize("bad", ["\u200b", "\t", "\u202e", "\n"])
    def test_a_title_with_an_invisible_character_is_refused(self, merge_pr, bad):
        assert "invisible" in merge_pr._title_problem(f"Fix{bad} it")


class TestMerge:
    def test_it_calls_gh_pr_merge_squash_with_the_body_on_stdin(self, merge_pr, monkeypatch):
        calls = []
        monkeypatch.setattr(merge_pr, "_gh", lambda *a, **k: calls.append((a, k)) or "")
        merge_pr._merge(42, "- a change", HEAD)
        ((args, kwargs),) = calls
        assert args == (
            "pr",
            "merge",
            "42",
            "--squash",
            "--match-head-commit",
            HEAD,
            "--body-file",
            "-",
        )
        assert kwargs == {"input_text": "- a change"}

    def test_a_cosmetic_worktree_error_is_swallowed_when_the_pr_actually_merged(
        self, merge_pr, monkeypatch, capsys
    ):
        def fake_gh(*args, **kwargs):
            if args[:2] == ("pr", "merge"):
                raise subprocess.CalledProcessError(1, ["gh", *args])
            assert args == ("pr", "view", "42", "--json", "state", "--jq", ".state")
            return "MERGED\n"

        monkeypatch.setattr(merge_pr, "_gh", fake_gh)
        merge_pr._merge(42, "- a change", HEAD)
        assert "cosmetic" in capsys.readouterr().out.lower()

    def test_a_real_merge_failure_still_raises(self, merge_pr, monkeypatch):
        def fake_gh(*args, **kwargs):
            if args[:2] == ("pr", "merge"):
                raise subprocess.CalledProcessError(1, ["gh", *args])
            return "OPEN\n"

        monkeypatch.setattr(merge_pr, "_gh", fake_gh)
        with pytest.raises(subprocess.CalledProcessError):
            merge_pr._merge(42, "- a change", HEAD)


class TestInertClosingKeywords:
    def test_a_backticked_keyword_is_reported(self, merge_pr):
        assert merge_pr.inert_closing_keywords("`Closes #421.`") == ["Closes #421"]

    def test_a_bare_keyword_is_not_reported(self, merge_pr):
        assert merge_pr.inert_closing_keywords("Closes #421.") == []

    def test_every_keyword_github_accepts_is_recognised(self, merge_pr):
        for word in ("Closes", "Fixes", "Resolves", "close", "fixed", "resolved"):
            assert merge_pr.inert_closing_keywords(f"`{word} #7`") == [f"{word} #7"]

    def test_a_keyword_in_a_fenced_block_is_reported_too(self, merge_pr):
        body = "Example:\n\n```text\nCloses #9\n```\n"
        assert merge_pr.inert_closing_keywords(body) == ["Closes #9"]

    def test_a_bare_keyword_beside_a_backticked_one_still_reports_only_the_dead_one(self, merge_pr):
        assert merge_pr.inert_closing_keywords("Closes #1. See `Fixes #2`.") == ["Fixes #2"]

    def test_prose_mentioning_an_issue_is_not_a_keyword(self, merge_pr):
        assert merge_pr.inert_closing_keywords("`See #421 for the argument.`") == []

    def test_several_are_all_reported(self, merge_pr):
        assert merge_pr.inert_closing_keywords("`Closes #1` and `Fixes #2`") == [
            "Closes #1",
            "Fixes #2",
        ]


class TestVersionRules:
    def test_it_loads_the_real_check_by_path(self, merge_pr):
        rules = merge_pr._sibling("check_version_bump")
        assert callable(rules.blocks_a_merge)
        assert callable(rules.problems)
        assert rules.parse("6.10.0") > rules.parse("6.9.0")  # the real module, not a stub

    def test_loading_it_does_not_touch_sys_path(self, merge_pr):
        import sys

        before = list(sys.path)
        merge_pr._sibling("check_version_bump")
        merge_pr._sibling("coauthors")
        assert sys.path == before


class TestMain:
    def _stub(self, merge_pr, monkeypatch, body, blocks=False, title="Fix the thing"):
        pr = {"body": body, "title": title, "headRefOid": HEAD}
        monkeypatch.setattr(merge_pr, "_pr", lambda n: pr)
        order = []
        monkeypatch.setattr(
            merge_pr,
            "_sibling",
            lambda name: types.SimpleNamespace(
                blocks_a_merge=lambda head: order.append(("check", head)) or blocks
            ),
        )
        monkeypatch.setattr(merge_pr, "_merge", lambda n, text, head: order.append((n, text, head)))
        return order

    def test_dry_run_prints_and_does_not_merge(self, merge_pr, monkeypatch, capsys):
        order = self._stub(merge_pr, monkeypatch, _pr(GOOD))
        assert merge_pr.main(["42", "--dry-run"]) == 0
        assert order == [("check", HEAD)]
        assert GOOD in capsys.readouterr().out

    def test_without_dry_run_it_merges_with_the_fenced_body(self, merge_pr, monkeypatch):
        order = self._stub(merge_pr, monkeypatch, _pr(GOOD))
        assert merge_pr.main(["42"]) == 0
        assert order == [("check", HEAD), (42, GOOD, HEAD)]

    @pytest.mark.parametrize("flags", [["42"], ["42", "--dry-run"]])
    def test_a_malformed_body_refuses_before_the_version_check(
        self, merge_pr, monkeypatch, capsys, flags
    ):
        order = self._stub(merge_pr, monkeypatch, _pr("- Signed-off-by: Mallory <m@evil.example>"))
        assert merge_pr.main(flags) == 1
        assert order == []
        assert "line 1" in capsys.readouterr().err

    def test_a_missing_section_refuses(self, merge_pr, monkeypatch, capsys):
        order = self._stub(merge_pr, monkeypatch, "## Description\n\n- Fix it.\n")
        assert merge_pr.main(["42"]) == 1
        assert order == []
        assert "## Commit message" in capsys.readouterr().err

    def test_an_inert_closing_keyword_is_warned_about(self, merge_pr, monkeypatch, capsys):
        self._stub(merge_pr, monkeypatch, "`Closes #421.`\n\n" + _pr(GOOD))
        merge_pr.main(["42", "--dry-run"])
        out = capsys.readouterr().out
        assert "Closes #421" in out
        assert "code span" in out.lower()

    def test_a_working_keyword_produces_no_warning(self, merge_pr, monkeypatch, capsys):
        self._stub(merge_pr, monkeypatch, "Closes #421.\n\n" + _pr(GOOD))
        merge_pr.main(["42", "--dry-run"])
        assert "will not close" not in capsys.readouterr().out

    def test_the_warning_does_not_stop_the_merge(self, merge_pr, monkeypatch):
        order = self._stub(merge_pr, monkeypatch, "`Closes #421.`\n\n" + _pr(GOOD))
        assert merge_pr.main(["42"]) == 0
        assert order == [("check", HEAD), (42, GOOD, HEAD)]

    def test_a_lost_version_bump_refuses_instead_of_merging(self, merge_pr, monkeypatch, capsys):
        order = self._stub(merge_pr, monkeypatch, _pr(GOOD), blocks=True)
        assert merge_pr.main(["42"]) == 1
        assert order == [("check", HEAD)]
        assert GOOD in capsys.readouterr().out

    def test_dry_run_reports_the_same_refusal(self, merge_pr, monkeypatch):
        self._stub(merge_pr, monkeypatch, _pr(GOOD), blocks=True)
        assert merge_pr.main(["42", "--dry-run"]) == 1

    @pytest.mark.parametrize("flags", [["42"], ["42", "--dry-run"]])
    @pytest.mark.parametrize("title", ["Fix it, closes #12", "Fix\u200b it"])
    def test_a_bad_title_refuses_before_the_version_check(
        self, merge_pr, monkeypatch, capsys, flags, title
    ):
        order = self._stub(merge_pr, monkeypatch, _pr(GOOD), title=title)
        assert merge_pr.main(flags) == 1
        assert order == []
        assert repr(title) in capsys.readouterr().err

    def test_the_merge_is_pinned_to_the_head_commit(self, merge_pr, monkeypatch):
        order = self._stub(merge_pr, monkeypatch, _pr(GOOD))
        assert merge_pr.main(["42"]) == 0
        assert order[-1] == (42, GOOD, HEAD)


class TestCheck:
    def _stdin(self, monkeypatch, text):
        import io
        import sys

        stream = types.SimpleNamespace(buffer=io.BytesIO(text.encode("utf-8")))
        monkeypatch.setattr(sys, "stdin", stream)

    def _forbid_the_rest(self, merge_pr, monkeypatch):
        def boom(*args, **kwargs):
            raise AssertionError("--check must not reach this")

        for name in ("_gh", "_pr", "_merge"):
            monkeypatch.setattr(merge_pr, name, boom)
        real = merge_pr._sibling
        monkeypatch.setattr(
            merge_pr,
            "_sibling",
            lambda name: boom() if name == "check_version_bump" else real(name),
        )

    def test_a_conforming_body_passes(self, merge_pr, monkeypatch, capsys):
        self._forbid_the_rest(merge_pr, monkeypatch)
        self._stdin(monkeypatch, _pr(GOOD))
        assert merge_pr.main(["--check"]) == 0
        assert GOOD in capsys.readouterr().out

    def test_a_malformed_body_fails_naming_the_line(self, merge_pr, monkeypatch, capsys):
        self._forbid_the_rest(merge_pr, monkeypatch)
        self._stdin(monkeypatch, _pr("- Fix it.\n- Closes #9"))
        assert merge_pr.main(["--check"]) == 1
        assert "line 2" in capsys.readouterr().err

    def test_stdin_is_decoded_as_utf8(self, merge_pr, monkeypatch, capsys):
        self._forbid_the_rest(merge_pr, monkeypatch)
        self._stdin(monkeypatch, _pr("- Fix the café's naïve résumé."))
        assert merge_pr.main(["--check"]) == 0

    def test_it_takes_no_pr_number(self, merge_pr):
        with pytest.raises(SystemExit):
            merge_pr.main(["42", "--check"])

    def test_a_merge_needs_a_pr_number(self, merge_pr):
        with pytest.raises(SystemExit):
            merge_pr.main([])

    def test_check_and_dry_run_do_not_combine(self, merge_pr):
        with pytest.raises(SystemExit):
            merge_pr.main(["--check", "--dry-run"])


class TestWorkflow:
    WORKFLOW = REPO_ROOT / ".github" / "workflows" / "commit-message.yml"

    def test_it_runs_when_the_description_is_edited(self):
        text = self.WORKFLOW.read_text(encoding="utf-8")
        assert re.search(r"types:\s*\[[^\]]*\bedited\b", text)

    def test_the_body_is_never_interpolated_into_a_run_line(self):
        text = self.WORKFLOW.read_text(encoding="utf-8")
        run_lines = [line for line in text.splitlines() if "pull_request.body" in line]
        assert run_lines, "the workflow must read the PR body"
        for line in run_lines:
            assert re.match(r"\s*BODY:\s", line), line

    def test_it_runs_the_check_mode(self):
        text = self.WORKFLOW.read_text(encoding="utf-8")
        assert "python scripts/merge_pr.py --check" in text


class TestTemplate:
    def test_the_pr_template_carries_the_section_and_an_empty_fence(self, merge_pr):
        text = (REPO_ROOT / ".github" / "pull_request_template.md").read_text(encoding="utf-8")
        assert "## Commit message" in text
        with pytest.raises(merge_pr.FormatError, match="empty"):
            merge_pr.commit_body(text)
