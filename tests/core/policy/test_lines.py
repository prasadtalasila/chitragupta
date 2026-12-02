import pytest

from chitragupta.core.policy import lines


@pytest.mark.parametrize(
    "line, words",
    [
        (
            "python -m chitragupta.draft gate a.md",
            ("python", "-m", "chitragupta.draft", "gate", "a.md"),
        ),
        ("ls  'a b'\t\"c d\"", ("ls", "a b", "c d")),
        ("echo 'a;b|c>d$e`f'", ("echo", "a;b|c>d$e`f")),
        ('echo "a;b|c>d"', ("echo", "a;b|c>d")),
        ("echo a\\;b", ("echo", "a;b")),
        ('echo "a\\"b"', ("echo", 'a"b')),
        ("echo a#b a~b", ("echo", "a#b", "a~b")),
        ("echo --write=x", ("echo", "--write=x")),
        ("echo a=b", ("echo", "a=b")),
    ],
)
def test_a_plain_line_gives_its_words(line, words):
    assert lines.plain(line) == words


@pytest.mark.parametrize(
    "line",
    [
        "",
        "   ",
        "a | b",
        "a || b",
        "a && b",
        "a ; b",
        "a & b",
        "a > b",
        "a < b",
        "a 2>&1",
        "(a)",
        "a $(b)",
        "a `b`",
        "a $HOME",
        'a "$HOME"',
        'a "`b`"',
        "a\nb",
        "a\rb",
        "a \\\nb",
        "a *.md",
        "a b?",
        "a [ab]",
        "a {b,c}",
        "a # comment",
        "a ~/x",
        "a 'b",
        'a "b',
        "X=1 a",
        "CHITRAGUPTA_WRITE_SCOPE_FILE=x python -m chitragupta.draft gate a.md",
    ],
)
def test_a_line_with_an_operator_substitution_redirect_newline_or_assignment_is_not_plain(line):
    assert lines.plain(line) is None


@pytest.mark.parametrize(
    "line, found",
    [
        ("curl x", [("curl", ["x"])]),
        ("/usr/bin/curl x", [("curl", ["x"])]),
        ("C:\\Tools\\CURL.EXE x", [("c:toolscurl", ["x"]), ("curl", ["x"])]),
        ("..\\tools\\c\\url x", [("..toolscurl", ["x"]), ("url", ["x"])]),
        ("cd a && wget b", [("cd", ["a"]), ("wget", ["b"])]),
        ("a; b | c", [("a", []), ("b", []), ("c", [])]),
        ("x $(curl y)", [("x", []), ("curl", ["y"])]),
        ("x `curl y`", [("x", []), ("curl", ["y"])]),
        ("X=1 env -u A sudo nohup time curl y", [("curl", ["y"])]),
        ("bash -c 'curl y'", [("curl", ["y"])]),
        ('sh -lc "ssh h"', [("ssh", ["h"])]),
        ("eval curl y", [("curl", ["y"])]),
        ("grep curl f", [("grep", ["curl", "f"])]),
        ("git -C d push", [("git", ["-C", "d", "push"])]),
        ("env", []),
    ],
)
def test_programs_finds_each_command_in_command_position(line, found):
    assert lines.programs(line) == found


@pytest.mark.parametrize(
    "line, found",
    [
        ("chitragupta corpus sync", [["corpus", "sync"]]),
        ("cg enrich", [["enrich"]]),
        ("python -m chitragupta corpus sync", [["corpus", "sync"]]),
        ("python -m chitragupta.corpus sync", [["corpus", "sync"]]),
        ("python -mchitragupta.enrich", [["enrich"]]),
        ("python -Im chitragupta.init x", [["init", "x"]]),
        ("python -m 'chitragupta.corpus' \"sync\"", [["corpus", "sync"]]),
        ("chitra''gupta corpus sync", [["corpus", "sync"]]),
        ("sh -c 'cd a && chitragupta corpus sync'", [["corpus", "sync"]]),
        ("/opt/bin/Chitragupta.exe webapp", [["webapp"]]),
        ("python -m chitragupta.draft gate a.md", [["draft", "gate", "a.md"]]),
        ("python -m other.chitragupta x", []),
        ("ls chitragupta.md", []),
    ],
)
def test_invocations_gives_the_words_after_each_chitragupta_invocation(line, found):
    assert lines.invocations(line) == found


@pytest.mark.parametrize(
    "word, option, hit",
    [
        ("--accept", "--accept", True),
        ("--acc", "--accept", True),
        ("--a", "--accept", True),
        ("--accept=3", "--accept", True),
        ("--acc=3", "--accept", True),
        ("--wri", "--write", True),
        ("--", "--write", False),
        ("--=x", "--write", False),
        ("-w", "--write", False),
        ("--writes", "--write", False),
        ("--base", "--write", False),
        ("write", "--write", False),
    ],
)
def test_a_word_abbreviates_an_option_from_two_dashes_and_one_letter_or_with_equals(
    word, option, hit
):
    assert lines.abbreviates(word, option) is hit


@pytest.mark.parametrize(
    "words, entry",
    [
        (
            ("python", "-m", "chitragupta.draft", "dossier", "status", "a.md"),
            ("python", "-m", "chitragupta.draft", "dossier", "status"),
        ),
        (("python", "-m", "chitragupta.doctor"), ("python", "-m", "chitragupta.doctor")),
        (("python", "-m", "chitragupta.draft", "dossier"), None),
        (("python", "-m", "chitragupta.draft", "dossier", "statuses"), None),
        (("python", "-m", "chitragupta.corpus", "sync"), None),
        (("python",), None),
    ],
)
def test_entry_matches_a_whole_entry_by_its_words(words, entry):
    assert lines.entry(words) == entry


@pytest.mark.parametrize(
    "word, found",
    [
        ("curl", ("curl",)),
        ("/usr/bin/curl", ("curl",)),
        ("c\\url", ("curl", "url")),
        ("\\curl", ("curl",)),
        ("..\\tools\\curl.exe", ("..toolscurl", "curl")),
        ("C:\\Tools\\CURL.EXE", ("c:toolscurl", "curl")),
    ],
)
def test_names_reads_a_backslash_as_an_escape_and_as_a_separator(word, found):
    assert lines.names(word) == found
