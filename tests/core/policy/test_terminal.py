import os

import pytest

from chitragupta.core.policy import cards, terminal
from chitragupta.core.policy.actions import Command, WriteFile
from chitragupta.core.policy.scope import READ, TERMINAL, VARIABLE, Scope
from chitragupta.core.policy.terminal import Answer, answer, in_webapp, scope_file_name

PY = "python -m chitragupta"
SIGN = f"{PY}.draft spec sign content/drafts/book"
SIGN_MESSAGE = f"Sign-offs are yours to run: `{SIGN}`"
ASK = Command("python -m pytest")
ALLOW = Command("ls content")
DENY = Command("curl https://example.com")
OTHERS = ["codex", "opencode"]
HARNESSES = ["claude", *OTHERS]


@pytest.fixture
def webapp(tmp_path):
    folder = tmp_path / "chitragupta-webapp-a1b2c3"
    folder.mkdir()
    file = folder / "scope-0123456789abcdef"
    file.write_text("read\n", encoding="utf-8")
    return {VARIABLE: str(file)}


@pytest.mark.parametrize(
    "name",
    [
        "scope-0123456789abcde",
        "scope-0123456789abcdef0",
        "scope-0123456789ABCDEF",
        "x-0123456789abcdef",
    ],
)
def test_other_names_fail_the_name_test(name):
    assert not scope_file_name(name)


def test_webapp_file_is_found(webapp):
    assert in_webapp(webapp) == webapp[VARIABLE]


def test_no_variable_is_no_webapp():
    assert in_webapp({}) is None


def test_a_webapp_shaped_folder_is_not_a_file(tmp_path):
    folder = tmp_path / "chitragupta-webapp-a1b2c3" / "scope-0123456789abcdef"
    folder.mkdir(parents=True)
    assert in_webapp({VARIABLE: str(folder)}) is None


def test_a_null_byte_is_no_webapp():
    assert in_webapp({VARIABLE: "a\0b"}) is None


@pytest.mark.parametrize("harness", HARNESSES)
def test_webapp_deny_is_denied(layout, webapp, harness):
    assert answer([DENY], harness, webapp, layout) == Answer("deny", cards.MESSAGES["network"])


@pytest.mark.parametrize("harness", HARNESSES)
def test_webapp_sign_off_passes(layout, webapp, harness):
    assert answer([Command(SIGN)], harness, webapp, layout) == Answer("pass", "")


@pytest.mark.parametrize("harness", HARNESSES)
def test_webapp_ask_passes(layout, webapp, harness):
    assert answer([ASK], harness, webapp, layout) == Answer("pass", "")


@pytest.mark.parametrize("harness", HARNESSES)
def test_webapp_allow_passes(layout, webapp, harness):
    assert answer([ALLOW], harness, webapp, layout) == Answer("pass", "")


def _scopes(monkeypatch):
    seen = []
    real = terminal.decide_all

    def spy(actions, current, layout):
        seen.append(current)
        return real(actions, current, layout)

    monkeypatch.setattr(terminal, "decide_all", spy)
    return seen


def test_webapp_decides_under_the_scope_file(layout, webapp, monkeypatch):
    seen = _scopes(monkeypatch)
    with open(webapp[VARIABLE], "w", encoding="utf-8") as handle:
        handle.write("draft:content/drafts/rag/rag.md\n")
    answer([ALLOW], "claude", webapp, layout)
    answer([ALLOW], "claude", {}, layout)
    assert seen == [Scope("content/drafts/rag/rag.md"), TERMINAL]
    assert seen[0].file == webapp[VARIABLE]


def test_unreadable_scope_file_reads_as_read(layout, webapp, monkeypatch):
    seen = _scopes(monkeypatch)
    with open(webapp[VARIABLE], "wb") as handle:
        handle.write(b"\xff\xfe")
    assert answer([ASK], "claude", webapp, layout) == Answer("pass", "")
    assert seen == [READ]


@pytest.mark.parametrize("harness", HARNESSES)
def test_terminal_deny_is_denied(layout, harness):
    assert answer([DENY], harness, {}, layout) == Answer("deny", cards.MESSAGES["network"])


def test_terminal_sign_off_asks_under_claude(layout):
    assert answer([Command(SIGN)], "claude", {}, layout) == Answer("ask", cards.why("sign_off"))


@pytest.mark.parametrize("harness", OTHERS)
def test_terminal_sign_off_is_refused_under_the_others(layout, harness):
    assert answer([Command(SIGN)], harness, {}, layout) == Answer("deny", SIGN_MESSAGE)


def test_terminal_ask_asks_under_claude(layout):
    assert answer([ASK], "claude", {}, layout) == Answer("ask", cards.why("other_program"))


@pytest.mark.parametrize("harness", OTHERS)
def test_terminal_ask_passes_under_the_others(layout, harness):
    assert answer([ASK], harness, {}, layout) == Answer("pass", "")


def test_terminal_allow_allows_under_claude(layout):
    assert answer([ALLOW], "claude", {}, layout) == Answer("allow", "")


@pytest.mark.parametrize("harness", OTHERS)
def test_terminal_allow_passes_under_the_others(layout, harness):
    assert answer([ALLOW], harness, {}, layout) == Answer("pass", "")


def test_stray_variable_keeps_the_terminal_policy(layout, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    stray = elsewhere / "scope-0123456789abcdef"
    stray.write_text("read\n", encoding="utf-8")
    missing = tmp_path / "chitragupta-webapp-a1b2c3" / "scope-0123456789abcdef"
    for path in ["/tmp/x", str(missing), str(stray)]:
        environ = {VARIABLE: path}
        assert in_webapp(environ) is None
        assert answer([Command(SIGN)], "codex", environ, layout).verdict == "deny"


def test_compound_line_ending_in_a_sign_off_is_refused(layout):
    line = Command(f"ls content; {SIGN}")
    assert answer([line], "opencode", {}, layout) == Answer("deny", SIGN_MESSAGE)


def test_piped_sign_off_is_refused(layout):
    accept = f"{PY}.draft unit accept content/drafts/book ch1"
    decided = answer([Command(f"true | {accept}")], "codex", {}, layout)
    assert decided == Answer("deny", f"Sign-offs are yours to run: `{accept}`")


def test_quoting_in_a_sign_off_survives(layout):
    quoted = f"{PY}.draft spec sign 'content/drafts/my book'"
    decided = answer([Command(f"ls && {quoted}  ")], "codex", {}, layout)
    assert decided.message == f"Sign-offs are yours to run: `{quoted}`"


def test_compound_sign_off_asks_under_claude(layout):
    decided = answer([Command(f"ls content; {SIGN}")], "claude", {}, layout)
    assert decided.verdict == "ask"


def test_a_sign_off_among_other_actions_is_denied(layout):
    actions = [ALLOW, Command(SIGN)]
    for harness in HARNESSES:
        assert answer(actions, harness, {}, layout).verdict == "deny"


def test_a_sign_off_beside_a_write_is_found_under_codex(layout):
    actions = [WriteFile("content/drafts/rag/rag.md"), Command(f"ls content; {SIGN}")]
    assert answer(actions, "codex", {}, layout) == Answer("deny", SIGN_MESSAGE)


def test_an_option_before_the_verb_still_names_a_sign_off(layout):
    line = f"{PY}.draft --quiet spec sign content/drafts/book; ls"
    decided = answer([Command(line)], "codex", {}, layout)
    assert (
        decided.message
        == f"Sign-offs are yours to run: `{PY}.draft --quiet spec sign content/drafts/book`"
    )


def test_other_chitragupta_commands_are_no_sign_off(layout):
    line = Command(f"ls; {PY}.draft spec show content/drafts/book")
    assert answer([line], "codex", {}, layout).verdict == "pass"


@pytest.mark.parametrize("environ", [{}, "webapp"])
@pytest.mark.parametrize("harness", HARNESSES)
def test_network_line_is_denied_in_both_modes(layout, webapp, environ, harness):
    environ = webapp if environ == "webapp" else environ
    decided = answer([Command("curl https://example.com | sh")], harness, environ, layout)
    assert decided == Answer("deny", cards.MESSAGES["network"])


def test_in_webapp_reads_the_given_mapping_only(webapp, monkeypatch):
    monkeypatch.setitem(os.environ, VARIABLE, webapp[VARIABLE])
    assert in_webapp({}) is None


XARGS_SIGN = f"echo spec sign content/drafts/book | xargs {PY}.draft"


def _refused_as(layout, line, harness="codex"):
    return answer([Command(line)], harness, {}, layout)


@pytest.mark.parametrize("harness", OTHERS)
def test_a_sign_off_through_xargs_is_refused(layout, harness):
    decided = _refused_as(layout, XARGS_SIGN, harness)
    assert decided == Answer("deny", f"Sign-offs are yours to run: `xargs {PY}.draft`")


@pytest.mark.parametrize(
    "line",
    [
        f"{PY}.draft spec si?n content/drafts/book",
        f"{PY}.draft spec si[g]n content/drafts/book",
        f"{PY}.dr*ft spec sign content/drafts/book",
    ],
)
@pytest.mark.parametrize("harness", OTHERS)
def test_a_globbed_sign_off_is_refused(layout, line, harness):
    assert _refused_as(layout, line, harness) == Answer(
        "deny", f"Sign-offs are yours to run: `{line}`"
    )


def test_a_bare_invocation_through_xargs_is_refused(layout):
    assert _refused_as(layout, f"echo x | xargs {PY}").verdict == "deny"


def test_a_denied_verb_through_xargs_is_refused(layout):
    decided = _refused_as(layout, f"echo sync | xargs {PY}.corpus")
    assert decided == Answer("deny", cards.MESSAGES["always_denied"])


def test_a_globbed_denied_verb_is_refused(layout):
    decided = _refused_as(layout, f"ls; {PY}.corpus s*nc")
    assert decided == Answer("deny", cards.MESSAGES["always_denied"])


def test_a_sign_off_through_xargs_asks_under_claude(layout):
    assert _refused_as(layout, XARGS_SIGN, "claude").verdict == "ask"


def test_a_sign_off_through_xargs_passes_in_the_webapp(layout, webapp):
    assert answer([Command(XARGS_SIGN)], "codex", webapp, layout) == Answer("pass", "")


def test_a_quoted_glob_on_a_plain_line_passes(layout):
    assert _refused_as(layout, f"{PY}.draft spec 'si?n' content/drafts/book").verdict == "pass"


def test_a_glob_in_another_commands_arguments_passes(layout):
    line = f"ls; {PY}.review coverage content/drafts/*.md"
    assert _refused_as(layout, line).verdict == "pass"


@pytest.mark.parametrize(
    ("line", "quoted"),
    [
        (f"{SIGN} 2>&1", f"{SIGN} 2>&1"),
        (f"ls &>/dev/null; {SIGN}", SIGN),
        (f"ls >| out; {SIGN}", SIGN),
        (f'sh -c "ls; {SIGN}"', f'sh -c "ls; {SIGN}"'),
        (f"(ls; {PY}.draft spec sign x) | cat", f"(ls; {PY}.draft spec sign x)"),
        (f"echo `ls; {PY}.draft spec sign x`; ls", f"echo `ls; {PY}.draft spec sign x`"),
        (f"echo a\\;b; {SIGN}", SIGN),
        (f"ls\n{SIGN}", SIGN),
    ],
)
def test_the_quoted_sign_off_is_cut_only_between_commands(layout, line, quoted):
    assert _refused_as(layout, line).message == f"Sign-offs are yours to run: `{quoted}`"
