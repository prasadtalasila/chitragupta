import os

from chitragupta.core.review._paths import report_dir
from chitragupta.core.review._report_files import KINDS, filed, report_files
from tests.kits.draft import drafted_as

_SECOND = 1_000_000_000


def _at(path, seconds):
    os.utime(path, ns=(seconds * _SECOND, seconds * _SECOND))


def _report(draft, kind, suffix, seconds):
    path = report_dir(draft) / f"{draft.stem}.{kind}.{suffix}"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x", encoding="utf-8")
    _at(path, seconds)
    return path


def _by_kind(draft):
    return {report["kind"]: report for report in report_files(draft)}


def _draft(seconds=200):
    draft = drafted_as("# A\n")
    _at(draft, seconds)
    return draft


def test_a_report_older_than_the_draft_is_stale(isolated_config):
    draft = _draft()
    _report(draft, "support", "md", 100)
    assert _by_kind(draft)["support"]["stale"] is True


def test_a_report_as_old_as_the_draft_is_current(isolated_config):
    draft = _draft()
    _report(draft, "support", "json", 200)
    found = _by_kind(draft)["support"]
    assert found["stale"] is False
    assert found["md"] is None
    assert found["json"].replace("\\", "/").endswith("dt/survey.support.json")


def test_the_newer_of_markdown_and_json_decides(isolated_config):
    draft = _draft()
    _report(draft, "verbatim", "md", 100)
    _report(draft, "verbatim", "json", 300)
    assert _by_kind(draft)["verbatim"]["stale"] is False


def test_a_kind_never_run_is_neither_filed_nor_stale(isolated_config):
    draft = _draft()
    found = _by_kind(draft)["coverage"]
    assert not filed(found)
    assert (found["stale"], found["modified"]) == (False, None)


def test_every_kind_is_listed_then_other_suffixes_alphabetically(isolated_config):
    draft = _draft()
    _report(draft, "zeta", "md", 300)
    _report(draft, "beta", "md", 300)
    assert [report["kind"] for report in report_files(draft)] == [*KINDS, "beta", "zeta"]
