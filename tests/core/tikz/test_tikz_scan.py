import pytest

from chitragupta.core.figure import _focal, _wording
from chitragupta.core.tikz import area, node_names
from chitragupta.core.tikz._scan import declaration


def _read(text):
    found = declaration(text, 0)
    return found.name, found.label, text[found.opens :], text[found.end :]


@pytest.mark.parametrize(
    "text",
    [
        "[cgkey] (b) at (0,0) {B};",
        "[cgkey] at (0,0) (b) {B};",
        "[cgkey] at ($(a)!0.5!(c)$) (b) {B};",
        "[cgkey] (b) at (0,0) [draw] {B};",
        "[cgkey, label={[red]above:x}] (b) {B};",
        "[cgkey, label={a] (x)}] (b) {B};",
        r"[cgkey, label={$\{$}] (b) {B};",
        r"[cgkey, label={\[}] (b) {B};",
        r"[cgkey, label={$\}$}] (b) {B};",
    ],
)
def test_every_spelling_gives_one_reading(text):
    assert _read(text) == ("b", "B", "{B};", ";")
    assert "cgkey" in declaration(text, 0).options


def test_two_option_groups_are_both_kept():
    assert declaration("[cgkey] (b) [draw] {B};", 0).options == "cgkey,draw"


@pytest.mark.parametrize(
    "text, name, rest",
    [
        ("[cgkey] (b);", "b", ";"),
        ("[cgkey, node contents=B] (b) at (0,0);", "b", ";"),
        ("[cgkey] (b", "", ""),
        ("[cgkey] (b) at (0,0", "b", ""),
        ("[cgkey] at ($(a)+(1,0) {B};", "", ""),
        ("[cgkey (b) {B};", "", ""),
        ("[cgkey\\", "", ""),
    ],
)
def test_a_label_that_never_opens_is_none(text, name, rest):
    assert _read(text) == (name, None, rest, rest)
    assert "cgkey" in declaration(text, 0).options


def test_a_label_left_open_runs_to_the_end():
    assert _read("(b) {B") == ("b", "B", "{B", "")


def test_a_bracket_inside_braced_options_does_not_end_them():
    source = r"\node[draw, label={a] (x)}] (b) at (0,0) {B};"

    assert node_names(source) == ["b"]


def test_a_node_with_an_escaped_bracket_in_its_options_is_declared():
    assert node_names(r"\node[draw, label={\[}] (b) at (0,0) {B};") == ["b"]


def test_an_accent_after_an_escaped_brace_keeps_its_name():
    assert _focal.cgkey_nodes(r"\node[cgkey, label={$\{$}] (b) at (0,0) {B};") == ["b"]


def test_options_after_an_escaped_brace_do_not_take_in_the_next_node():
    source = "\\node[draw, label={$\\{$}] (a) {A};\n\\node[cgkey] (b) {B};\n"

    assert _focal.cgkey_nodes(source) == ["b"]


def test_a_tag_after_an_escaped_brace_in_its_options_is_read():
    source = r"\draw (a) -- node[label={$\{$}] {one two three four} (b);"

    assert [found.rule for found in _wording.wording_rules(source)[1]] == ["w2-tag"]


def test_an_unbalanced_escaped_brace_in_a_tag_does_not_take_in_the_next():
    source = "\\draw (a) -- node {$\\{x$} (c) -- node {one two three four} (b);\n"

    assert [(found.rule, found.target) for found in _wording.wording_rules(source)[1]] == [
        ("w2-tag", 'tag "one two three four"')
    ]


def test_area_is_width_by_height():
    assert area((1.0, 2.0, 4.0, 6.0)) == 12.0
