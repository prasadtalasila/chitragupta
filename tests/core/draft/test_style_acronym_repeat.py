import pytest

from chitragupta.core.draft import style_acronym_repeat, style_rules


def _run(tmp_path, text, name="d.md"):
    draft = tmp_path / name
    draft.write_text(text, encoding="utf-8")
    return style_acronym_repeat.findings(draft)


FIRST = "We use an asset administration shell (AAS).\n\n"


def test_a_second_expansion_is_reported_for_a_person_to_judge(tmp_path):
    [found] = _run(tmp_path, FIRST + "Each asset administration\nshell (AAS) has parts.\n")
    assert found["rule"] == "chitragupta.AcronymRepeat"
    assert found["repair"] == "review"
    assert found["line"] == 4
    assert found["match"] == "asset administration shell (AAS)"
    assert "line 1 already did" in found["message"]


def test_a_third_expansion_adds_no_second_finding(tmp_path):
    assert len(_run(tmp_path, FIRST * 3)) == 1


def test_an_expansion_with_more_words_than_letters_is_read_whole(tmp_path):
    text = "The supervisory control and data acquisition (SCADA) layer.\n\n" * 2
    [found] = _run(tmp_path, text)
    assert found["match"] == "supervisory control and data acquisition (SCADA)"


@pytest.mark.parametrize(
    "text",
    [
        FIRST + "The AAS has parts.\n",
        FIRST + "It is one of them (AAS).\n",
        "See Part (II).\n\nSee Part (II).\n",
        FIRST + "> An asset administration shell (AAS) is a shell.\n",
        FIRST + 'They call it "an asset administration shell (AAS) for all".\n',
        FIRST + "They call it ``an asset administration shell (AAS) for all''.\n",
        FIRST + "```text\nasset administration shell (AAS)\n```\n",
        FIRST + "## References\n\nAsset administration shell (AAS).\n",
        "Uses ein Übertragungs Äquivalent (ÜÄq).\n\nUses ein Übertragungs Äquivalent (ÜÄq).\n",
        "Unter der Übung (über).\n\nUnter der Übung (über).\n",
    ],
)
def test_what_is_not_a_second_expansion(tmp_path, text):
    assert _run(tmp_path, text) == []


def test_an_acronym_with_a_non_ascii_capital_is_checked(tmp_path):
    text = "The Übertragungs Ämter Organisation (ÜÄO) met.\n\n" * 2
    [found] = _run(tmp_path, text)
    assert found["match"] == "Übertragungs Ämter Organisation (ÜÄO)"
    assert found["line"] == 3


def test_draft_style_runs_it():
    assert style_acronym_repeat.findings in style_rules.PYTHON_CHECKS
