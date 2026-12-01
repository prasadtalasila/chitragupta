import pytest

from scripts import gen_schemas

REGENERATE = "python -m scripts.gen_schemas"


@pytest.fixture(scope="module")
def rendered():
    gen_schemas.load()
    return gen_schemas.render()


def _on_disk():
    root = gen_schemas.ROOT
    return {
        path.relative_to(root).as_posix(): path
        for path in sorted(root.rglob("*" + gen_schemas.SUFFIX))
    }


def test_no_schema_file_is_missing_or_left_over(rendered):
    on_disk = set(_on_disk())
    assert (sorted(set(rendered) - on_disk), sorted(on_disk - set(rendered))) == ([], []), (
        f"assets/schemas/ is out of date: run `{REGENERATE}`"
    )


def test_every_schema_file_is_byte_for_byte_what_the_generator_writes(rendered):
    stale = [
        rel
        for rel, path in _on_disk().items()
        if rel in rendered and path.read_bytes() != rendered[rel].encode("utf-8")
    ]
    assert stale == [], f"assets/schemas/ is out of date: run `{REGENERATE}`"
