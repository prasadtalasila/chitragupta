import os

import pytest

from tests.webapp.authored import HEADERS, SURVEY, SURVEY_DOSSIER, TRUST, TUTORIAL, UNIT_DRAFT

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


NOW = 2_000_000_000 * 10**9
SECOND = 10**9


@pytest.fixture
def sidecar(project):
    """The survey's sources all of one time, and a way to put an evidence file down beside them."""
    for source in (SURVEY, f"{SURVEY_DOSSIER}/evidence.md", f"{SURVEY_DOSSIER}/sections.md"):
        _set_mtime(project / source, NOW)

    def put(fmt, seconds):
        path = project / RENDERED / f"survey.evidence.{fmt}"
        path.write_text("evidence", encoding="utf-8")
        _set_mtime(path, NOW + seconds * SECOND)

    return put


def _evidence(client, draft=SURVEY):
    return _files(client, draft)["evidence"]


def _shown(evidence):
    return {
        entry["format"]: entry["stale"] for entry in evidence["files"] if entry["path"] is not None
    }


def test_the_evidence_counts_what_the_draft_cites_and_keeps_words_from(project, client):
    found = _evidence(client)
    assert (found["papers"], found["quotes"], found["genre_emits"]) == (5, 5, True)
    assert [entry["format"] for entry in found["files"]] == ORDER
    assert _shown(found) == {}
    kept = project / SURVEY_DOSSIER / "evidence.md"
    first = "## `sample_dt_overview_2024`\n\nquote: One span.\nquote: Another span.\n"
    kept.write_text(f"{first}\n## `sample_absent_2020`\n\nquote: Not cited.\n", encoding="utf-8")
    found = _evidence(client)
    assert (found["papers"], found["quotes"]) == (1, 2)


def test_a_draft_with_no_dossier_has_no_quotes_and_a_genre_nobody_knows(project, client):
    (project / "content/drafts/loose.md").write_text("# D\n\nText.\n", encoding="utf-8")
    found = _evidence(client, "content/drafts/loose.md")
    assert (found["papers"], found["quotes"], found["genre_emits"]) == (0, 0, True)
    assert found["said"] == "Nothing is quoted yet from the papers this draft cites."


def test_a_latex_draft_is_read_by_its_own_citations(project, client):
    assert _evidence(client, TRUST)["papers"] > 0


def test_a_genre_whose_skill_makes_no_evidence_file_says_so(project, client):
    assert _evidence(client, TUTORIAL)["genre_emits"] is False


def test_an_evidence_file_as_new_as_its_sources_is_current(project, client, sidecar):
    sidecar("md", 0)
    sidecar("pdf", 1)
    found = _evidence(client)
    assert (_shown(found), found["said"]) == ({"pdf": False, "md": False}, None)
    assert found["files"][0]["path"] == f"{RENDERED}/survey.evidence.pdf"


@pytest.mark.parametrize(
    "source", [SURVEY, f"{SURVEY_DOSSIER}/evidence.md", f"{SURVEY_DOSSIER}/sections.md"]
)
def test_an_evidence_file_older_than_a_source_is_stale(project, client, sidecar, source):
    sidecar("md", 1)
    sidecar("pdf", 1)
    _set_mtime(project / source, NOW + 2 * SECOND)
    answer = _files(client)
    assert _shown(answer["evidence"]) == {"pdf": True, "md": True}
    assert answer["evidence"]["said"] == (
        "Out of date: the draft, its kept evidence or its sections changed after this file was "
        "made."
    )


@pytest.mark.parametrize("name", ["evidence.md", "scope.md"])
def test_an_unreadable_dossier_file_is_said_on_the_card_and_the_rest_answers(
    project, client, sidecar, name
):
    sidecar("md", 1)
    path = project / SURVEY_DOSSIER / name
    path.write_bytes("caf\u00e9".encode("latin-1"))
    _set_mtime(path, NOW)
    found = _files(client)
    assert {entry["format"] for entry in found["files"] if entry["path"]} == {"pdf", "md"}
    evidence = found["evidence"]
    assert f"{name} is not UTF-8 text (byte 0xe9" in evidence["problem"]
    assert (evidence["papers"], evidence["quotes"], evidence["genre_emits"]) == (0, 0, True)
    assert (_shown(evidence), evidence["said"]) == ({"md": False}, None)


def test_a_failure_nobody_can_explain_is_not_hidden(project, client, monkeypatch):
    def broken(*_args, **_kwargs):
        raise OSError("odd")

    monkeypatch.setattr("chitragupta.core.draft.evidence_appendix.quoted_spans", broken)
    with pytest.raises(OSError, match="odd"):
        _get(client)


def test_readable_evidence_has_no_problem(project, client):
    assert _evidence(client)["problem"] is None


def test_a_stale_evidence_file_does_not_make_the_render_stale(project, client, sidecar):
    for fmt in ("pdf", "md"):
        _set_mtime(project / RENDERED / f"survey.{fmt}", NOW)
    sidecar("md", -1)
    assert _files(client)["stale"] is False


@pytest.mark.parametrize("markdown", [2, None])
def test_an_evidence_pdf_older_than_its_markdown_is_never_offered(
    project, client, sidecar, markdown
):
    sidecar("pdf", 1)
    if markdown is not None:
        sidecar("md", markdown)
    assert "pdf" not in _shown(_evidence(client))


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
