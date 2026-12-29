import pytest

from chitragupta.core.markup import quote_spans


@pytest.mark.parametrize(
    ("text", "latex", "quoted"),
    [
        (r'M\"uller tests it. He says "no".', True, ['"no"']),
        (r'She said "M\"uller is right" today.', True, [r'"M\"uller is right"']),
        (r"na\"{\i}ve and Schr\"odinger", True, []),
        (r'a line\\"quoted" end', True, ['"quoted"']),
        (r"He said \"a b\" here.", False, [r'"a b\"']),
        ('He said "a b" here.', False, ['"a b"']),
        ('He said "a b" here.', True, ['"a b"']),
        ('a 5" pipe and "a b"', True, ['"a b"']),
    ],
)
def test_a_latex_umlaut_is_not_a_quotation_mark(text, latex, quoted):
    found = quote_spans.double_quoted(text, latex=latex)
    assert [text[start:end] for start, end in found] == quoted
