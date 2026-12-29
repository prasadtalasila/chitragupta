import pytest

from chitragupta.core.draft import dossier, unit
from chitragupta.core.draft.unit._accept_many import (
    build_unit_accept_many,
    unit_accept_many_verdict,
)
from chitragupta.core.draft.unit._commands import build_unit_accept, build_unit_status
from chitragupta.core.corpus.ledger_refusals import NoLedger
from tests.skeleton_kit import set_line
from tests.kits.book import UNIT_SPEC

BOOK_SPEC = UNIT_SPEC


def _ids(book):
    return [row["id"] for row in build_unit_status(str(book))["units"]]


HEADINGS = {
    "ch-model": ("What a model is", "What it leaves out"),
    "ch-data": ("The link", "Its failure modes"),
}


def _write(book, name, prose):
    sections = "".join(f"## {heading}\n\n{prose}\n\n" for heading in HEADINGS.get(name, ()))
    (book / f"{name}.md").write_text(f"# {name}\n\n{sections}", encoding="utf-8")


def test_a_first_acceptance_records_no_grounding_and_each_unit_its_own_record(signed_book):
    first, second = _ids(signed_book)[:2]
    for name in (first, second):
        _write(signed_book, name, "Prose.")
    payload = build_unit_accept_many(str(signed_book), [first, second])
    assert payload["accepted"] == 2
    assert [(row["unit"], row["accepted"], row["sources"]) for row in payload["units"]] == [
        (first, True, []),
        (second, True, []),
    ]
    assert payload["units"][0]["input_digest"] != payload["units"][1]["input_digest"]
    assert [unit.state(signed_book, name) for name in (first, second)] == ["accepted"] * 2
    assert unit_accept_many_verdict(payload) == 0


def test_a_re_accept_keeps_the_grounding_recorded_with_it(signed_book):
    name = _ids(signed_book)[0]
    _write(signed_book, name, "Prose citing @smith_example_2024.")
    build_unit_accept(str(signed_book), name, sources=["smith_example_2024"])
    _write(signed_book, name, "Prose changed, citing @smith_example_2024.")
    assert unit.state(signed_book, name) == "stale: draft changed since accepted"
    (row,) = build_unit_accept_many(str(signed_book), [name])["units"]
    assert (row["accepted"], row["sources"]) == (True, ["smith_example_2024"])
    assert unit.recorded_sources(signed_book, name) == ["smith_example_2024"]
    assert unit.state(signed_book, name) == "accepted"


def test_a_unit_the_gate_refuses_is_reported_and_the_others_go_on(signed_book):
    bad, good, missing = _ids(signed_book)[0], _ids(signed_book)[1], "no-such-unit"
    _write(signed_book, bad, "Prose citing @not_in_the_ledger_2000.")
    _write(signed_book, good, "Prose.")
    payload = build_unit_accept_many(str(signed_book), [bad, good, missing, good])
    assert [(row["unit"], row["accepted"]) for row in payload["units"]] == [
        (bad, False),
        (good, True),
        (missing, False),
    ]
    assert "citation gate refuses" in payload["units"][0]["reason"]
    assert "is not a unit" in payload["units"][2]["reason"]
    assert payload["units"][0]["input_digest"] is None
    assert not unit.record_path(signed_book, bad).exists()
    assert (payload["accepted"], unit_accept_many_verdict(payload)) == (1, 1)


@pytest.mark.parametrize("stage", ["skeleton-planned", "skeleton", "expanding"])
def test_a_skeleton_is_never_accepted(signed_book, stage):
    first, second = _ids(signed_book)[:2]
    for name in (first, second):
        _write(signed_book, name, "Prose.")
        dossier.init(signed_book / f"{name}.md", "textbook-chapter")
    set_line(signed_book / f"{first}.md", stage)
    set_line(signed_book / f"{second}.md", "draft")
    with pytest.raises(unit.UnitError, match=f"is at {stage}: its full draft is not written"):
        build_unit_accept(str(signed_book), first, sources=[])
    payload = build_unit_accept_many(str(signed_book), [first, second])
    assert [row["accepted"] for row in payload["units"]] == [False, True]


def test_a_unit_with_no_recorded_acceptance_has_no_sources(signed_book):
    assert unit.recorded_sources(signed_book, _ids(signed_book)[0]) == []


def test_an_unreadable_record_is_no_grounding(signed_book):
    name = _ids(signed_book)[0]
    unit.record_path(signed_book, name).parent.mkdir(parents=True, exist_ok=True)
    unit.record_path(signed_book, name).write_text("{", encoding="utf-8")
    assert unit.recorded_sources(signed_book, name) == []


def test_a_missing_ledger_stops_the_whole_call(book_dir, isolated_config):
    from chitragupta.core.draft.spec._commands import build_spec_sign
    from tests.kits.book import write_book_spec

    write_book_spec(book_dir, UNIT_SPEC)
    build_spec_sign(str(book_dir))
    name = _ids(book_dir)[0]
    _write(book_dir, name, "Prose.")
    with pytest.raises(NoLedger):
        build_unit_accept_many(str(book_dir), [name])


def test_a_ledger_that_goes_missing_part_way_keeps_the_units_already_recorded(
    signed_book, monkeypatch
):
    first, second = _ids(signed_book)[:2]
    third = "never-reached"
    for name in (first, second):
        _write(signed_book, name, "Prose.")
    from chitragupta.core.draft.unit import _accept_many

    real = _accept_many.accept_unit

    def lose_the_ledger(book, name, sources, **options):
        if name == second:
            raise NoLedger("the ledger is gone\nsecond line")
        return real(book, name, sources, **options)

    monkeypatch.setattr(_accept_many, "accept_unit", lose_the_ledger)
    payload = build_unit_accept_many(str(signed_book), [first, second, third])
    assert [(row["unit"], row["accepted"]) for row in payload["units"]] == [
        (first, True),
        (second, False),
        (third, False),
    ]
    assert payload["units"][1]["reason"] == "not accepted, the call stopped: the ledger is gone"
    assert unit.state(signed_book, first) == "accepted"
    assert (payload["accepted"], unit_accept_many_verdict(payload)) == (1, 1)
