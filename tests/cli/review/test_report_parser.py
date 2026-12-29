import argparse

import pytest

from chitragupta.cli.review import _emit, _registry

WORDS = {
    "authorship": ("Path to the draft", "report"),
    "figure": ("Path to the draft whose figures to check", "findings"),
    "quotation": ("Path to the draft to check", "verdicts"),
    "support": ("Path to the draft to check", "findings"),
    "union": ("Path to the assembled document (e.g. book.tex)", "findings"),
}


@pytest.mark.parametrize("aid", sorted(WORDS))
def test_an_aids_own_words_are_in_its_parser(aid):
    parser = _registry.AIDS[aid][0].build_parser()
    draft, printed = WORDS[aid]
    helps = {action.dest: action.help for action in parser._actions}
    assert list(helps) == ["help", "draft", "json", "write", "formats"]
    assert helps["draft"] == draft
    assert helps["json"].startswith(f"Print the {printed} as JSON instead of as text. --write ")


def test_only_a_parser_made_here_gets_the_description():
    given = argparse.ArgumentParser()
    assert _emit.report_parser(given, "About it.", draft="d", printed="p") is given
    assert given.description is None
    assert _emit.report_parser(None, "About it.", draft="d", printed="p").description == "About it."
