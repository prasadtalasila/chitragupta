import json
from types import SimpleNamespace

import pytest

from chitragupta.cli import _run
from chitragupta.cli import main as front
from chitragupta.cli.corpus import ledger as ledger_cli
from chitragupta.cli.review import uncited
from chitragupta.core import review
from tests.core.review.test_review_units import a_draft
from tests.document_schemas import (
    FIXTURE,
    Printed,
    assert_matches_schema,
    filed_form,
    mismatch,
    pytest_runtest_call,
    schema_path,
)

BAD_REFUSAL = {
    "verb": "corpus ledger",
    "command": "c",
    "version": "v",
    "refusal": {"reason": "usage", "message": "m", "exit_code": "2"},
    "notes": [],
}


def aid_run(capsys):
    draft = a_draft("A bare claim.\n")
    assert uncited.main([str(draft), "--json", "--write", "--formats", "md"]) == 0
    printed = json.loads(capsys.readouterr().out)
    filed = json.loads(review.report_path(draft, "uncited", "json").read_text(encoding="utf-8"))
    return printed, filed


class TestPrinted:
    def test_a_real_document_is_checked_once_and_passes(
        self, ledger_con, capsys, printed_documents
    ):
        assert ledger_cli.main(["--json"]) == 0
        capsys.readouterr()
        assert printed_documents.checked == ["corpus ledger"]
        assert printed_documents.mismatches == []

    def test_a_refusal_document_is_checked_against_the_refusal_schema(
        self, ledger_corpus, capsys, printed_documents
    ):
        assert ledger_cli.main(["--collection", "nonexistent", "--json"]) == 2
        capsys.readouterr()
        assert printed_documents.checked == ["refusal"]
        assert printed_documents.mismatches == []

    def test_each_json_lines_line_is_checked_against_its_verbs_schema(
        self, isolated_config, capsys, printed_documents
    ):
        front.main(["enrich", "--json"])
        kinds = [json.loads(line)["kind"] for line in capsys.readouterr().out.splitlines()]
        assert kinds == ["start", "refusal"]
        assert printed_documents.checked == ["enrich", "enrich"]
        assert printed_documents.mismatches == []

    def test_a_planted_mismatch_names_the_verb_the_path_and_the_rule(
        self, capsys, printed_documents
    ):
        _run.print_document(BAD_REFUSAL)
        capsys.readouterr()
        assert printed_documents.mismatches == [
            "corpus ledger: at $.refusal.exit_code: '2' is not of type 'integer' "
            "(rule 'type' at properties/refusal/properties/exit_code/type)"
        ]
        printed_documents.mismatches.clear()

    def test_a_planted_line_mismatch_names_its_verb_and_path(self, capsys, printed_documents):
        _run.write_line({"kind": "start", "verb": "corpus sync", "command": "c", "version": "v"})
        _run.write_line(
            {"kind": "progress", "done": "1", "total": 2, "citekey": "k", "outcome": "parsed"}
        )
        capsys.readouterr()
        assert printed_documents.checked == ["corpus sync", "corpus sync"]
        (found,) = printed_documents.mismatches
        assert found.startswith("corpus sync: at $.done: '1' is not of type 'integer' (rule 'type'")
        printed_documents.mismatches.clear()

    def test_a_line_before_its_start_line_is_a_mismatch(self, capsys, printed_documents):
        _run.write_line({"kind": "progress"})
        capsys.readouterr()
        assert printed_documents.mismatches == ["a 'progress' line printed before its start line"]
        printed_documents.mismatches.clear()

    def test_a_verb_with_no_schema_is_a_mismatch(self, capsys, printed_documents):
        _run.print_document({"verb": "x run"})
        capsys.readouterr()
        assert printed_documents.mismatches == [f"x run: no schema at {schema_path('x run')}"]
        printed_documents.mismatches.clear()

    def test_what_the_cli_does_not_print_as_a_document_is_not_checked(
        self, capsys, printed_documents
    ):
        _run.print_document({"view": "no verb"})
        json.dumps(BAD_REFUSAL)
        capsys.readouterr()
        assert printed_documents.checked == []


class TestTheHook:
    def test_a_test_that_printed_a_mismatch_fails(self):
        printed = Printed()
        printed.mismatches.append("doctor: at $: wrong")
        hook = pytest_runtest_call(SimpleNamespace(funcargs={FIXTURE: printed}))
        next(hook)
        with pytest.raises(AssertionError, match=r"doctor: at \$: wrong"):
            hook.send(None)

    def test_a_clean_test_keeps_its_result(self):
        hook = pytest_runtest_call(SimpleNamespace(funcargs={}))
        next(hook)
        with pytest.raises(StopIteration) as stopped:
            hook.send("result")
        assert stopped.value.value == "result"


class TestFiled:
    def test_a_filed_report_matches_the_filed_form(self, isolated_config, capsys):
        printed, filed = aid_run(capsys)
        assert_matches_schema(filed, filed=True)
        assert_matches_schema(printed)
        assert "written" in printed and "written" not in filed

    def test_the_filed_form_refuses_what_only_the_printed_document_has(
        self, isolated_config, capsys
    ):
        printed, filed = aid_run(capsys)
        assert mismatch(filed, "review uncited") == (
            "review uncited: at $: 'written' is a required property (rule 'required' at required)"
        )
        assert "'written' was unexpected" in mismatch(printed, "review uncited", filed=True)

    def test_the_filed_form_drops_the_keys_from_every_member_of_a_union(self):
        schema = json.loads(schema_path("review agenda").read_text(encoding="utf-8"))
        filed = filed_form(schema)
        for member in filed["anyOf"]:
            found = filed["$defs"][member["$ref"].rsplit("/", 1)[1]]
            assert not {"written", "accepted_now", "unaccepted_now"} & set(found["properties"])
            assert not {"written", "accepted_now", "unaccepted_now"} & set(found["required"])
        assert "written" in json.dumps(schema)
