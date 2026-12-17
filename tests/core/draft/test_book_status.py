import pytest

from chitragupta.core.draft.book._run import build_book_assemble
from chitragupta.core.draft.book._status_command import build_book_status
from chitragupta.core.draft.book._types import AssembleStatus
from chitragupta.core.draft.spec import SpecError
from tests.core.draft import book_kit

BOOK_SPEC = book_kit.OUTLINE


def test_a_book_nobody_assembled_has_no_assembly(signed_book):
    payload = build_book_status(str(signed_book))
    assert payload["assembly"] is None
    assert payload["book"].replace("\\", "/").endswith("content/drafts/twins")
    assert payload["folder"].replace("\\", "/").endswith("content/rendered/twins")


def test_the_last_assembly_is_the_status_file_whole(signed_book, monkeypatch):
    book_kit.write_units(signed_book)
    book_kit.accept_units(signed_book)
    book_kit.stub_toolchain(monkeypatch)
    built = build_book_assemble(str(signed_book))
    assert build_book_status(str(signed_book))["assembly"] == {
        key: built[key] for key in AssembleStatus.__annotations__
    }


def test_a_book_outside_the_drafts_folder_is_refused(isolated_config):
    with pytest.raises(SpecError):
        build_book_status(str(isolated_config.CONTENT_DIR.parent / "elsewhere"))
