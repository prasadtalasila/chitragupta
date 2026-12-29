import re

import pytest

from chitragupta.core.draft import references_section
from chitragupta.core.draft import style_typeset
from chitragupta.core.review import _claims
from tests.conftest import REPO_ROOT
from tests.kits.draft import draft_with

URL = "https://github.com/INTO-CPS-Association/plant-controller"

HEADINGS = [
    ("## References", True),
    ("## Bibliography", True),
    ("## Works cited", True),
    ("## Works Cited", True),
    ("## REFERENCES", True),
    ("## 6. References", True),
    ("## 6) Bibliography", True),
    ("## 1.14 Works cited", True),
    ("## A. References", True),
    ("## IV. Bibliography", True),
    ("## Introduction", False),
    ("## References and notes", False),
    ("## Further References", False),
    ("## Reference", False),
    ("## Bibliographic notes", False),
    ("## See. References", False),
]


def section_reader(heading: str) -> bool:
    return references_section.has_section(f"# D\n\nProse.\n\n{heading}\n\nEntry.\n")


def claims_reader(heading: str) -> bool:
    sentences = _claims.claim_sentences(f"# D\n\nProse here.\n\n{heading}\n\nThe entry asserts.\n")
    return "The entry asserts." not in [s.text for s in sentences]


def typeset_reader(heading: str, tmp_path) -> bool:
    body = f"# D\n\nProse.\n\n{heading}\n\n[1] A. Author, {URL}\n"
    return style_typeset.findings(draft_with(body, tmp_path)) == []


@pytest.mark.parametrize(("heading", "is_bibliography"), HEADINGS)
def test_all_three_readers_agree(heading, is_bibliography, tmp_path):
    assert section_reader(heading) is is_bibliography
    assert claims_reader(heading) is is_bibliography
    assert typeset_reader(heading, tmp_path) is is_bibliography


def test_the_two_composing_readers_use_the_shared_title():
    assert references_section.REFERENCE_TITLE in _claims.REFERENCE_TITLE.pattern
    assert references_section.REFERENCE_TITLE in style_typeset._REFERENCES_RE.pattern


def test_further_reading_is_the_typeset_check_s_exemption_alone(tmp_path):
    assert typeset_reader("## Further reading", tmp_path)
    assert not section_reader("## Further reading")
    assert not claims_reader("## Further reading")


SETEXT_HEADINGS = [
    ("References\n==========", True),
    ("6. References\n-------------", True),
    ("Bibliography\n---", True),
    ("Works cited\n===========", True),
    ("Introduction\n------------", False),
    ("References and notes\n====", False),
]


@pytest.mark.parametrize(("heading", "is_bibliography"), SETEXT_HEADINGS)
def test_all_three_readers_agree_on_a_setext_heading(heading, is_bibliography, tmp_path):
    assert section_reader(heading) is is_bibliography
    assert claims_reader(heading) is is_bibliography
    assert typeset_reader(heading, tmp_path) is is_bibliography


def _vale_references_pattern() -> "re.Pattern[str]":
    config = (REPO_ROOT / "assets" / "vale" / "vale.ini").read_text(encoding="utf-8")
    block = re.search(r"^BlockIgnores = (.+?)(?=\n[A-Z]|\n\n)", config, re.S | re.M).group(1)
    [found] = [p for p in re.split(r",\s*\\?\n\s*", block) if "References" in p]
    return re.compile(found.strip().replace("\\z", "\\Z"))


def _ignored_lines(pattern: "re.Pattern[str]", text: str) -> set[int]:
    lines: set[int] = set()
    for match in pattern.finditer(text):
        first = text.count("\n", 0, match.start(1))
        lines.update(range(first, first + match.group(1).rstrip("\n").count("\n") + 1))
    return lines


STEP_SAMPLES = [
    "# D\n\nProse.\n\n## References\n\n[1] A.\n\n## Appendix\n\nMore.\n",
    "# D\n\nProse.\n\nReferences\n==========\n\n[1] A.\n\nAppendix\n--------\n\nMore.\n",
    "# D\n\nProse.\n\n6. References\n-------------\n\n[1] A.\n\n## Appendix\n\nMore.\n",
    "# D\n\n## Bibliography\n\n[1] A.\n\n---\n\n[2] B.\n\nNotes\n=====\n\nMore.\n",
    "# D\n\nProse.\n\n---\n\nMore prose.\n",
]


@pytest.mark.parametrize("text", STEP_SAMPLES)
def test_the_vale_ignore_and_the_typeset_check_skip_the_same_lines(text):
    vale = _ignored_lines(_vale_references_pattern(), text)
    typeset = _ignored_lines(style_typeset._REFERENCES_RE, text)
    assert vale == typeset
