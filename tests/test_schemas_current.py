import json

import pytest

from chitragupta.webapp._guards import BODY_LIMITS, TOO_LARGE, UPLOAD
from scripts import gen_schemas

REGENERATE = "python -m scripts.gen_schemas"
SUFFIXES = (gen_schemas.SUFFIX, gen_schemas.PARAMS)
TABLES = (gen_schemas.READ_VIEWS, gen_schemas.WRITE_VIEWS, gen_schemas.UPLOAD_LIMIT)


@pytest.fixture(scope="module")
def rendered():
    gen_schemas.load()
    return gen_schemas.files()


def _on_disk(root):
    found = {
        path.relative_to(root).as_posix(): path
        for suffix in SUFFIXES
        for path in sorted(root.rglob("*" + suffix))
    }
    views = {name: root / name for name in TABLES}
    return {**found, **{name: path for name, path in views.items() if path.is_file()}}


def _missing_and_left_over(root, rendered):
    on_disk = set(_on_disk(root))
    return sorted(set(rendered) - on_disk), sorted(on_disk - set(rendered))


def _stale(root, rendered):
    return [
        rel
        for rel, path in _on_disk(root).items()
        if rel in rendered and path.read_bytes() != rendered[rel].encode("utf-8")
    ]


def test_no_schema_or_spec_file_is_missing_or_left_over(rendered):
    assert _missing_and_left_over(gen_schemas.ROOT, rendered) == ([], []), (
        f"assets/schemas/ is out of date: run `{REGENERATE}`"
    )


def test_every_schema_and_spec_file_is_byte_for_byte_what_the_generator_writes(rendered):
    assert _stale(gen_schemas.ROOT, rendered) == [], (
        f"assets/schemas/ is out of date: run `{REGENERATE}`"
    )


def test_a_hand_edited_spec_is_stale_and_a_removed_one_missing(rendered, tmp_path):
    gen_schemas.write(tmp_path)
    edited = tmp_path / "corpus" / "ledger.params.json"
    edited.write_text(edited.read_text(encoding="utf-8").replace('"str"', '"int"', 1))
    (tmp_path / "draft" / "gate.params.json").unlink()
    assert _stale(tmp_path, rendered) == ["corpus/ledger.params.json"]
    assert _missing_and_left_over(tmp_path, rendered) == (["draft/gate.params.json"], [])


def test_the_upload_limit_the_page_holds_is_the_servers():
    held = json.loads((gen_schemas.ROOT / gen_schemas.UPLOAD_LIMIT).read_text(encoding="utf-8"))
    assert held == {"bytes": BODY_LIMITS[UPLOAD], "said": TOO_LARGE}


@pytest.mark.parametrize("name", [gen_schemas.READ_VIEWS, gen_schemas.WRITE_VIEWS])
def test_a_hand_edited_views_file_is_stale_and_a_removed_one_missing(rendered, tmp_path, name):
    gen_schemas.write(tmp_path)
    views = tmp_path / name
    views.write_text(views.read_text(encoding="utf-8").replace("/api/", "/apx/", 1))
    assert _stale(tmp_path, rendered) == [name]
    views.unlink()
    assert _missing_and_left_over(tmp_path, rendered) == ([name], [])
