import pytest

from chitragupta.cli.review import coverage
from chitragupta.core.draft import dossier
from tests.cli._refusal import refusal_in
from tests.core.review.citation_coverage.test_candidates import (
    ANOMALY,
    DRAFT,
    INTEROP,
    _corpus,
    _draft,
    _filed,
)

pytestmark = pytest.mark.usefixtures(_corpus.__name__)


def test_section_prints_rank_citekey_and_query_then_the_rejected(isolated_config, capsys):
    draft = _draft()
    _filed(draft)
    (dossier.dossier_dir(draft) / "rejected.md").write_text(f"| `{INTEROP}` | q | off topic |\n")
    assert coverage.main([str(draft), "--section", "Keeping the twin true"]) == 0
    out = capsys.readouterr().out
    assert f"  2  {ANOMALY}  staleness budget drift" in out
    assert f"Already rejected:\n  {INTEROP}  off topic" in out


def test_section_prints_every_section_with_that_heading(isolated_config, capsys):
    draft = _draft(DRAFT.replace("## Using the state stream", "## Keeping the twin true"))
    _filed(draft)
    assert coverage.main([str(draft), "--section", "Keeping the twin true"]) == 0
    out = capsys.readouterr().out
    assert "## Keeping the twin true (line 3)" in out
    assert "## Keeping the twin true (line 7)" in out


def test_reject_says_what_it_wrote(isolated_config, capsys):
    draft = _draft()
    _filed(draft)
    assert coverage.main([str(draft), "--reject", INTEROP, "--reason", "off topic"]) == 0
    assert f"Rejected {INTEROP} in rejected.md" in capsys.readouterr().out


def test_unreject_says_what_it_removed(isolated_config, capsys):
    draft = _draft()
    _filed(draft)
    coverage.main([str(draft), "--reject", INTEROP])
    assert coverage.main([str(draft), "--unreject", INTEROP]) == 0
    assert f"Unrejected {INTEROP}" in capsys.readouterr().out


def test_queries_are_optional(isolated_config, capsys):
    draft = _draft()
    assert coverage.main([str(draft)]) == 0
    assert (
        "Queries: ['staleness budget drift', 'state stream detectors']" in capsys.readouterr().out
    )


def test_a_section_with_nothing_rejected_lists_only_its_rows(isolated_config, capsys):
    draft = _draft()
    _filed(draft)
    assert coverage.main([str(draft), "--section", "Using the state stream"]) == 0
    assert "Already rejected" not in capsys.readouterr().out


@pytest.mark.parametrize(
    ("flags", "code", "reason", "said"),
    [
        (["--section", "Nowhere"], 2, "usage", "has no section 'Nowhere'"),
        (["--reject", "not_a_candidate"], 2, "usage", "is not a coverage candidate"),
    ],
)
@pytest.mark.parametrize("as_json", [False, True])
def test_an_unknown_section_or_key_is_refused_in_one_line(
    isolated_config, capsys, flags, code, reason, said, as_json
):
    draft = _draft()
    _filed(draft)
    capsys.readouterr()
    _refused([str(draft), *flags], capsys, as_json, (code, reason, said))


@pytest.mark.parametrize("as_json", [False, True])
def test_no_recorded_queries_is_refused_in_one_line(isolated_config, capsys, as_json):
    draft = _draft()
    (dossier.dossier_dir(draft) / "retrieval.md").unlink()
    _refused([str(draft)], capsys, as_json, (1, "not_found", "no recorded retrieval queries"))


@pytest.mark.parametrize("as_json", [False, True])
def test_a_reject_with_no_filed_report_is_refused_in_one_line(isolated_config, capsys, as_json):
    draft = _draft()
    _refused([str(draft), "--reject", INTEROP], capsys, as_json, (1, "not_found", "--write"))


@pytest.mark.parametrize("as_json", [False, True])
@pytest.mark.parametrize("k", ["0", "-3"])
def test_k_below_one_is_refused_in_one_line(isolated_config, capsys, as_json, k):
    draft = _draft()
    _refused([str(draft), "--k", k], capsys, as_json, (2, "usage", "--k must be >= 1"))


def _refused(argv, capsys, as_json, expected):
    code, reason, said = expected
    assert coverage.main([*argv, *(["--json"] if as_json else [])]) == code
    out, err = capsys.readouterr()
    assert said in err
    assert err.count("\n") == 1
    if as_json:
        refusal_in(out, "review coverage", reason, code)
    else:
        assert out == ""
