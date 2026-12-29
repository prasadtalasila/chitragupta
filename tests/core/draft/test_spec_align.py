import pytest

from chitragupta.core.draft import spec
from chitragupta.core.draft.spec._align import chapter_draft
from tests.kits.book import ALIGN_SPEC


BOOK_SPEC = ALIGN_SPEC


@pytest.mark.parametrize("escaping", ["../../x", "a/../../b"])
def test_chapter_draft_refuses_an_id_that_leaves_the_book(book, escaping):
    with pytest.raises(spec.SpecError, match="does not resolve inside"):
        chapter_draft(book, escaping)


def test_chapter_draft_refuses_an_absolute_id(book, tmp_path):
    with pytest.raises(spec.SpecError, match="does not resolve inside"):
        chapter_draft(book, str(tmp_path / "evil"))


def test_chapter_draft_refuses_an_id_the_platform_cannot_resolve(book):
    with pytest.raises(spec.SpecError, match="does not resolve inside"):
        chapter_draft(book, "ch\x00what")
