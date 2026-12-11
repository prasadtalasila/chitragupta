import os

import pytest

from tests.webapp.authored import HEADERS, SURVEY, UNIT_DRAFT

RENDERED = "content/rendered/dt-overview"
ORDER = ["pdf", "md", "tex", "docx"]


def _get(client, draft=SURVEY, **extra):
    return client.get("/api/draft/rendered", params={"draft": draft, **extra}, headers=HEADERS)


def _files(client, draft=SURVEY):
    answer = _get(client, draft)
    assert answer.status_code == 200, answer.text
    return answer.json()


def _set_mtime(path, ns):
    os.utime(path, ns=(ns, ns))


def test_the_four_formats_in_order_with_paths_that_exist_or_none(project, client):
    found = _files(client)
    assert (found["draft"], found["folder"]) == (SURVEY, RENDERED)
    assert [entry["format"] for entry in found["files"]] == ORDER
    assert found["draft_modified"].endswith("Z")
    for entry in found["files"]:
        on_disk = project / RENDERED / f"survey.{entry['format']}"
        if on_disk.is_file():
            assert entry["path"] == f"{RENDERED}/survey.{entry['format']}"
            assert entry["size"] == on_disk.stat().st_size
            assert entry["modified"].endswith("Z")
        else:
            assert (entry["path"], entry["size"], entry["modified"]) == (None, None, None)
            assert entry["stale"] is False
    assert {entry["format"] for entry in found["files"] if entry["path"]} == {"pdf", "md"}


def test_an_output_older_than_the_draft_is_stale(project, client):
    draft_ns = (project / SURVEY).stat().st_mtime_ns
    for fmt in ("pdf", "md"):
        _set_mtime(project / RENDERED / f"survey.{fmt}", draft_ns)
    _set_mtime(project / RENDERED / "survey.md", draft_ns - 1_000_000_000)
    found = _files(client)
    stale = {entry["format"]: entry["stale"] for entry in found["files"]}
    assert stale == {"pdf": False, "md": True, "tex": False, "docx": False}
    assert found["stale"] is True


def test_an_output_as_new_as_the_draft_is_not_stale(project, client):
    draft_ns = (project / SURVEY).stat().st_mtime_ns
    for fmt in ("pdf", "md"):
        _set_mtime(project / RENDERED / f"survey.{fmt}", draft_ns)
    found = _files(client)
    assert all(entry["stale"] is False for entry in found["files"])
    assert found["stale"] is False


def test_a_draft_never_rendered_has_four_missing_files_and_is_not_stale(project, client):
    found = _files(client, UNIT_DRAFT)
    assert found["folder"] == "content/rendered/twin-basics"
    assert all(entry["path"] is None for entry in found["files"])
    assert found["stale"] is False


@pytest.mark.parametrize("draft", ["papers/a.md", "config.toml", "content/review/x.md"])
def test_a_draft_outside_the_drafts_folder_is_refused(project, client, draft):
    assert _get(client, draft).status_code == 422


def test_a_draft_not_on_disk_is_404(project, client):
    assert _get(client, "content/drafts/nope.md").status_code == 404


def test_the_route_takes_no_other_parameter(project, client):
    assert _get(client, write="1").status_code == 422


def _markdown(client, draft=SURVEY):
    return client.get("/api/draft/rendered/markdown", params={"draft": draft}, headers=HEADERS)


def test_the_rendered_markdown_is_the_file_when_the_draft_has_no_math_md(project, client):
    answer = _markdown(client)
    assert answer.status_code == 200, answer.text
    found = answer.json()
    assert found["path"] == f"{RENDERED}/survey.md"
    assert found["text"] == (project / RENDERED / "survey.md").read_text(encoding="utf-8")


def test_the_rendered_markdown_turns_a_math_md_span_into_dollar_math(project, client):
    (project / RENDERED / "survey.md").write_text("set `k = 4` now\n", encoding="utf-8")
    mapping = project / "content/dossiers/dt-overview/survey/math.md"
    row = "| ASCII | LaTeX |\n| --- | --- |\n| `k = 4` | `k = 4` |\n"
    mapping.write_text(row, encoding="utf-8")
    assert _markdown(client).json()["text"] == "set $k = 4$ now\n"


def test_no_rendered_markdown_is_404(project, client):
    (project / RENDERED / "survey.md").unlink()
    assert _markdown(client).status_code == 404


def test_the_rendered_markdown_of_a_draft_outside_the_drafts_folder_is_refused(project, client):
    assert _markdown(client, "papers/a.md").status_code == 422
