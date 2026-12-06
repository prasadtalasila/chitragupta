from chitragupta.cli.draft._registry_lines import page_lines


def test_the_cli_says_an_earlier_copy_was_removed():
    event = {"page": {"target": "s.tex", "what": "solutions", "written": False}}
    (line,) = list(page_lines(event))
    assert "s.tex not written, and any earlier copy removed" in str(line)
