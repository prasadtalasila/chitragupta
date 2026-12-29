import json

import pytest

from chitragupta.cli.draft import spec as spec_cli
from chitragupta.cli.draft import unit as unit_cli
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import spec, unit
from chitragupta.core.draft.spec._commands import build_spec_sign
from tests.conftest import make_reference
from tests.kits.book import UNIT_SPEC, write_unit_draft


BOOK_SPEC = GOOD_SPEC = UNIT_SPEC


TWO_CHAPTER_SPEC = (
    GOOD_SPEC
    + """
### Chapter 2: What a twin costs {#ch-cost}

#### The bill {#sec-bill}

Establish who pays, and for which half.
"""
)


@pytest.fixture
def two_chapter_book(isolated_config):
    path = isolated_config.DRAFTS_DIR / "twins"
    spec_file = spec.spec_path(path)
    spec_file.parent.mkdir(parents=True, exist_ok=True)
    spec_file.write_text(TWO_CHAPTER_SPEC, encoding="utf-8")
    return path


def sign_off(book):
    build_spec_sign(str(book))


ESCAPE_ID = "../../../pwned"
ESCAPING_SPEC = GOOD_SPEC.replace("{#ch-model}", "{#" + ESCAPE_ID + "}")


def test_a_book_outside_content_drafts_is_refused_by_the_cli(isolated_config, tmp_path, capsys):
    assert unit_cli.main(["status", str(tmp_path / "elsewhere")]) == 1
    assert "not under" in capsys.readouterr().err


def test_contract_prints_the_slice_and_the_digest(book, capsys):
    assert unit_cli.main(["contract", str(book), "ch-model"]) == 0
    out = capsys.readouterr().out
    assert "The model half" in out
    assert unit.input_digest(unit.contract(book, "ch-model", [])) in out
    assert "not signed off" in out


def test_contract_as_json_is_what_a_skill_reads(book, capsys):
    assert (
        unit_cli.main(
            ["contract", str(book), "ch-model", "--source", "smith_example_2024", "--json"]
        )
        == 0
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["sources"] == ["smith_example_2024"]
    assert payload["input_digest"] == unit.input_digest(
        unit.contract(book, "ch-model", ["smith_example_2024"])
    )
    assert payload["signed_off"] is False


def test_contract_refuses_a_unit_the_outline_does_not_hold(book, capsys):
    assert unit_cli.main(["contract", str(book), "sec-nope"]) == 1
    assert "sec-nope" in capsys.readouterr().err


def test_accept_records_the_unit_and_what_it_cites(book, example_ledger, capsys):
    sign_off(book)
    write_unit_draft(book, "ch-model")
    capsys.readouterr()
    assert unit_cli.main(["accept", str(book), "ch-model", "--source", "smith_example_2024"]) == 0
    record = json.loads(unit.record_path(book, "ch-model").read_text(encoding="utf-8"))
    assert record["unit"] == "ch-model"
    assert record["citekeys"] == ["smith_example_2024"]
    assert record["sources"] == ["smith_example_2024"]
    assert record["input_digest"] == unit.input_digest(
        unit.contract(book, "ch-model", ["smith_example_2024"])
    )


def test_accept_does_not_record_a_commented_out_citation(book, example_ledger, capsys):
    sign_off(book)
    draft = book / "ch-model.tex"
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(
        "\\section{What a model is}\n"
        "A paragraph citing \\citep{smith_example_2024}.\n"
        "% Dropped in review: \\citep{dropped2024}\n"
        "\\section{What it leaves out}\n"
        "The abstraction half.\n",
        encoding="utf-8",
    )
    capsys.readouterr()
    assert unit_cli.main(["accept", str(book), "ch-model"]) == 0
    record = json.loads(unit.record_path(book, "ch-model").read_text(encoding="utf-8"))
    assert record["citekeys"] == ["smith_example_2024"]


def test_accept_refuses_an_outline_nobody_signed_off(book, example_ledger, capsys):
    write_unit_draft(book, "ch-model")
    assert unit_cli.main(["accept", str(book), "ch-model"]) == 1
    assert "signed off" in capsys.readouterr().err
    assert not unit.record_path(book, "ch-model").exists()


def test_accept_still_works_on_a_chapter_nobody_edited(two_chapter_book, example_ledger, capsys):
    book = two_chapter_book
    sign_off(book)
    write_unit_draft(book, "ch-cost")
    path = spec.spec_path(book)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "Establish that a twin is", "Establish plainly that a twin is"
        ),
        encoding="utf-8",
    )
    capsys.readouterr()
    assert unit_cli.main(["accept", str(book), "ch-cost", "--source", "smith_example_2024"]) == 0
    assert unit.record_path(book, "ch-cost").is_file()


def test_accept_refuses_a_unit_in_the_chapter_that_was_edited(
    two_chapter_book, example_ledger, capsys
):
    book = two_chapter_book
    sign_off(book)
    write_unit_draft(book, "ch-model")
    path = spec.spec_path(book)
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "Establish that a twin is", "Establish plainly that a twin is"
        ),
        encoding="utf-8",
    )
    capsys.readouterr()
    assert unit_cli.main(["accept", str(book), "ch-model"]) == 1
    assert "signed off" in capsys.readouterr().err


def test_a_book_signed_before_chapter_digests_existed_still_accepts(
    two_chapter_book, example_ledger, capsys
):
    book = two_chapter_book
    write_unit_draft(book, "ch-model")
    text = spec.spec_path(book).read_text(encoding="utf-8")
    spec.signoff_path(book).parent.mkdir(parents=True, exist_ok=True)
    spec.signoff_path(book).write_text(
        f"# Sign-off\n\n- spec digest: `{spec.digest(text)}`\n", encoding="utf-8"
    )
    capsys.readouterr()
    assert unit_cli.main(["accept", str(book), "ch-model", "--source", "smith_example_2024"]) == 0


def test_accept_refuses_a_unit_that_has_no_draft(book, capsys):
    sign_off(book)
    capsys.readouterr()
    assert unit_cli.main(["accept", str(book), "ch-model"]) == 1
    assert "no draft" in capsys.readouterr().err


def test_accept_refuses_a_draft_the_citation_gate_rejects(book, example_ledger, capsys):
    sign_off(book)
    write_unit_draft(book, "ch-model", "Citing @not_in_the_ledger_2030.\n")
    capsys.readouterr()
    assert unit_cli.main(["accept", str(book), "ch-model"]) == 1
    assert "gate" in capsys.readouterr().err
    assert not unit.record_path(book, "ch-model").exists()


def test_accepting_the_same_unit_twice_writes_the_same_bytes(book, example_ledger):
    sign_off(book)
    write_unit_draft(book, "ch-model")
    unit_cli.main(["accept", str(book), "ch-model"])
    first = unit.record_path(book, "ch-model").read_text(encoding="utf-8")
    unit_cli.main(["accept", str(book), "ch-model"])
    assert unit.record_path(book, "ch-model").read_text(encoding="utf-8") == first


def test_status_reports_every_section_and_refuses_while_any_is_unwritten(book, capsys):
    sign_off(book)
    capsys.readouterr()
    assert unit_cli.main(["status", str(book)]) == 1
    out = capsys.readouterr().out
    assert "ch-model" in out and "ch-data" in out
    assert out.count("unwritten") == 2


def test_a_written_unit_nobody_accepted_reads_as_drafted(book, capsys):
    sign_off(book)
    write_unit_draft(book, "ch-model")
    capsys.readouterr()
    assert unit_cli.main(["status", str(book)]) == 1
    assert "drafted" in capsys.readouterr().out


def test_a_book_whose_units_are_all_accepted_passes(book, example_ledger, capsys):
    sign_off(book)
    for unit_id in ("ch-model", "ch-data"):
        write_unit_draft(book, unit_id)
        unit_cli.main(["accept", str(book), unit_id])
    capsys.readouterr()
    assert unit_cli.main(["status", str(book)]) == 0
    out = capsys.readouterr().out
    assert [line.split()[1] for line in out.splitlines() if line.startswith("  ch-")] == [
        "accepted",
        "accepted",
    ]
    assert "2 of 2 unit(s) accepted and current." in out


def test_an_edited_brief_makes_an_accepted_unit_stale(book, example_ledger, capsys):
    sign_off(book)
    write_unit_draft(book, "ch-model")
    unit_cli.main(["accept", str(book), "ch-model"])
    spec.spec_path(book).write_text(
        GOOD_SPEC.replace("a live data link", "a live data link, and nothing else"),
        encoding="utf-8",
    )
    capsys.readouterr()
    assert unit_cli.main(["status", str(book)]) == 1
    assert "inputs changed" in capsys.readouterr().out


def test_an_edited_draft_makes_an_accepted_unit_stale(book, example_ledger, capsys):
    sign_off(book)
    write_unit_draft(book, "ch-model")
    unit_cli.main(["accept", str(book), "ch-model"])
    write_unit_draft(book, "ch-model", "Rewritten, citing @smith_example_2024.\n")
    capsys.readouterr()
    assert unit_cli.main(["status", str(book)]) == 1
    assert "changed since accepted" in capsys.readouterr().out


def test_a_deleted_draft_makes_an_accepted_unit_unwritten_again(book, example_ledger, capsys):
    sign_off(book)
    write_unit_draft(book, "ch-model")
    unit_cli.main(["accept", str(book), "ch-model"])
    (book / "ch-model.md").unlink()
    capsys.readouterr()
    assert unit_cli.main(["status", str(book)]) == 1
    assert "unwritten" in capsys.readouterr().out


def test_a_record_that_is_not_readable_json_reads_as_drafted(book, example_ledger, capsys):
    sign_off(book)
    write_unit_draft(book, "ch-model")
    unit_cli.main(["accept", str(book), "ch-model"])
    unit.record_path(book, "ch-model").write_text("{not json", encoding="utf-8")
    capsys.readouterr()
    assert unit_cli.main(["status", str(book)]) == 1
    assert "drafted" in capsys.readouterr().out


@pytest.mark.parametrize("record", ["[]\n", "null\n", '"accepted"\n'])
def test_a_record_that_is_not_a_json_object_reads_as_drafted(book, example_ledger, capsys, record):
    sign_off(book)
    write_unit_draft(book, "ch-model")
    unit_cli.main(["accept", str(book), "ch-model"])
    unit.record_path(book, "ch-model").write_text(record, encoding="utf-8")
    capsys.readouterr()
    assert unit_cli.main(["status", str(book)]) == 1
    assert "drafted" in capsys.readouterr().out
    assert unit.recorded_sources(book, "ch-model") == []


def test_status_refuses_a_spec_that_does_not_parse(book, capsys):
    spec.spec_path(book).write_text("# Book\n\n## Part I\n", encoding="utf-8")
    assert unit_cli.main(["status", str(book)]) == 1
    assert "does not parse" in capsys.readouterr().err


def test_a_spec_whose_id_escapes_its_directory_does_not_parse(book, capsys):
    spec.spec_path(book).write_text(ESCAPING_SPEC, encoding="utf-8")
    assert spec_cli.main(["sign", str(book)]) == 1
    assert ESCAPE_ID in capsys.readouterr().err


def test_accept_refuses_a_unit_whose_id_escapes_and_writes_nothing(book, example_ledger, capsys):
    spec.spec_path(book).write_text(ESCAPING_SPEC, encoding="utf-8")
    spec.signoff_path(book).write_text(
        f"# Sign-off\n\n- spec digest: `{spec.digest(ESCAPING_SPEC)}`\n",
        encoding="utf-8",
    )
    book.mkdir(parents=True, exist_ok=True)
    draft = (book / f"{ESCAPE_ID}.md").resolve()
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(
        "# Ch\n\n## What a model is\n\nProse.\n\n## What it leaves out\n\nProse.\n",
        encoding="utf-8",
    )
    escape = (spec.spec_dir(book) / unit.UNITS_DIRNAME / f"{ESCAPE_ID}.json").resolve()
    assert not escape.is_relative_to(spec.spec_dir(book).resolve())
    assert unit_cli.main(["accept", str(book), ESCAPE_ID]) == 1
    assert "does not parse" in capsys.readouterr().err
    assert not escape.exists()


def test_the_verb_is_reachable_through_the_drafting_layers_front_door(book, capsys):
    from chitragupta.cli import draft

    assert draft.main(["unit", "contract", str(book), "ch-model"]) == 0
    assert "The model half" in capsys.readouterr().out


def test_no_subcommand_is_a_malformed_invocation():
    with pytest.raises(SystemExit) as exit_info:
        unit_cli.main([])
    assert exit_info.value.code == 2


def test_accept_refuses_a_source_that_is_not_in_the_ledger(book, example_ledger, capsys):
    sign_off(book)
    write_unit_draft(book, "ch-model")
    capsys.readouterr()
    assert unit_cli.main(["accept", str(book), "ch-model", "--source", "invented_source_2030"]) == 1
    assert "not in the ledger" in capsys.readouterr().err
    assert not unit.record_path(book, "ch-model").exists()


def test_accept_refuses_a_source_whose_pdf_never_parsed(book, example_ledger, capsys):
    ledger.upsert_reference(example_ledger, make_reference(citekey="web_page_2024"))
    sign_off(book)
    write_unit_draft(book, "ch-model")
    capsys.readouterr()
    assert unit_cli.main(["accept", str(book), "ch-model", "--source", "web_page_2024"]) == 1
    err = capsys.readouterr().err
    assert "web_page_2024 has no parsed PDF (status no_pdf)" in err
    assert not unit.record_path(book, "ch-model").exists()


def test_accept_names_an_absent_source_beside_an_unparsed_one(book, example_ledger, capsys):
    ledger.upsert_reference(example_ledger, make_reference(citekey="web_page_2024"))
    sign_off(book)
    write_unit_draft(book, "ch-model")
    capsys.readouterr()
    argv = ["accept", str(book), "ch-model", "--source", "web_page_2024"]
    assert unit_cli.main([*argv, "--source", "invented_source_2030"]) == 1
    err = capsys.readouterr().err
    assert "web_page_2024 has no parsed PDF (status no_pdf)" in err
    assert "invented_source_2030 is not in the ledger" in err


def test_accept_names_every_unknown_source_not_just_the_first(book, example_ledger, capsys):
    sign_off(book)
    write_unit_draft(book, "ch-model")
    capsys.readouterr()
    assert (
        unit_cli.main(
            [
                "accept",
                str(book),
                "ch-model",
                "--source",
                "invented_one_2030",
                "--source",
                "invented_two_2031",
            ]
        )
        == 1
    )
    err = capsys.readouterr().err
    assert "invented_one_2030" in err
    assert "invented_two_2031" in err


def test_accept_gates_the_very_text_it_records(book, example_ledger, monkeypatch, capsys):
    from chitragupta.core.draft import citation_gate

    sign_off(book)
    write_unit_draft(book, "ch-model", "Citing @smith_example_2024.\n")
    gated = []
    real = citation_gate.check_text

    def capture(path, text, known, unparsed=None):
        gated.append(text)
        return real(path, text, known, unparsed)

    monkeypatch.setattr(citation_gate, "check_text", capture)
    capsys.readouterr()
    assert unit_cli.main(["accept", str(book), "ch-model", "--source", "smith_example_2024"]) == 0
    record = json.loads(unit.record_path(book, "ch-model").read_text(encoding="utf-8"))
    assert len(gated) == 1
    assert record["output_digest"] == spec.digest(gated[0])


def test_accept_prints_the_gates_own_verdict(book, example_ledger, capsys):
    sign_off(book)
    write_unit_draft(book, "ch-model", "Citing @smith_example_2024.\n")
    capsys.readouterr()
    assert unit_cli.main(["accept", str(book), "ch-model", "--source", "smith_example_2024"]) == 0
    assert "citation(s), all verified against the ledger." in capsys.readouterr().out
