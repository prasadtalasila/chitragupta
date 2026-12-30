import sys

import pytest

from chitragupta.core.draft import snapshots
from chitragupta.core import config
from chitragupta.core.draft.authorship import journal_files, person_step
from chitragupta.core.draft.dossier import _versions, dossier_dir
from chitragupta.core.draft.dossier.archive import _tokens, build_dossier_export
from chitragupta.core.draft.dossier._versions_commands import build_dossier_snapshot
from chitragupta.core.draft.spec import signoff_path, spec_path
from chitragupta.core.draft.tldr import sidecar_path
from chitragupta.core.figure._layout import layout_names
from chitragupta.webapp._routes import _authored, draft_authored, project_authored
from tests.archive_kit import cut, tar_of
from tests.webapp._papers import OVERVIEW
from tests.webapp.authored import BOOK, HEADERS, SURVEY, confirm, confirmed

FIGURES = "content/drafts/dt-overview/figures"


def _scope(project):
    return (dossier_dir(project / SURVEY) / "scope.md").read_text("utf-8")


def test_set_language_records_it_in_scope_md(project, client):
    answer = confirmed(
        client, "/api/draft/dossier/set-language", {"draft": SURVEY, "language": "en-GB"}
    )
    assert answer.status_code == 200, answer.text
    assert "en-GB" in _scope(project)


def test_a_language_that_is_no_tag_is_422(project, client):
    body = {"draft": SURVEY, "language": "not a tag"}
    assert confirm(client, "/api/draft/dossier/set-language", body).status_code == 422


def test_a_tag_the_core_would_refuse_is_refused_in_its_words_before_the_write(project, client):
    body = {"draft": SURVEY, "language": "EN-gb"}
    said = confirm(client, "/api/draft/dossier/set-language", body)
    assert said.status_code == 422
    assert "is not a BCP-47 language tag" in said.json()["refusal"]["message"]


REFERENCES = "/api/draft/references"


def _said(client, **body):
    answer = confirm(client, REFERENCES, {"draft": SURVEY, **body})
    assert answer.status_code == 200, answer.text
    return answer.json()["text"]


def _drafted(project, heading):
    text = f"# D\n\nTwins [@{OVERVIEW}].\n{heading}"
    (project / SURVEY).write_text(text, encoding="utf-8")


def test_the_references_confirmation_says_what_the_section_replaces(project, client):
    _drafted(project, "\n# 6. References\n\nold\n")
    said = _said(client, heading="6. References")
    assert "under `## 6. References`" in said
    assert "in place of `# 6. References` and everything under it, up to the next heading" in said
    assert "will not find" not in said


def test_the_references_confirmation_says_a_new_section_goes_at_the_end(project, client):
    _drafted(project, "")
    said = _said(client)
    assert "the one paper" in said and "under `## References`" in said and "at the end" in said


def test_the_references_confirmation_warns_of_a_heading_no_later_run_finds(project, client):
    _drafted(project, "")
    assert "will not find a section called `Sources`" in _said(client, heading="Sources")


def test_the_references_confirmation_says_a_section_of_that_name_exists(project, client):
    _drafted(project, "\n## Sources\n\nText.\n")
    said = _said(client, heading="Sources")
    assert (
        "The draft already has a section called `Sources`, which stays, so it will have two" in said
    )


def test_the_references_confirmation_says_only_the_first_list_is_replaced(project, client):
    _drafted(project, "\n## References\n\nold\n\n## Bibliography\n\nkept\n")
    said = _said(client)
    assert "in place of `## References`" in said
    assert "The draft has 2 reference sections: only this first one is replaced" in said
    assert "already has a section" not in said


@pytest.mark.parametrize("heading", ["   ", "A\n\n# B"])
def test_a_heading_the_core_refuses_is_refused_before_the_write(project, client, heading):
    answer = confirm(client, REFERENCES, {"draft": SURVEY, "heading": heading})
    assert answer.status_code == 400
    assert answer.json()["refusal"]["message"].startswith("The heading ")


def test_the_references_confirmation_names_a_citation_the_corpus_lacks(project, client):
    (project / SURVEY).write_text("# D\n\nNo [@sample_absent_2020].\n", encoding="utf-8")
    answer = confirm(client, REFERENCES, {"draft": SURVEY})
    assert answer.status_code == 404
    said = answer.json()["refusal"]["message"]
    assert said.startswith(f"`{SURVEY}` cites what is not in your corpus: sample_absent_2020.")


def test_no_references_are_offered_for_a_draft_that_cites_nothing(project, client):
    (project / SURVEY).write_text("# D\n\nText.\n", encoding="utf-8")
    answer = confirm(client, REFERENCES, {"draft": SURVEY})
    assert answer.status_code == 422
    assert "cites no paper, so" in answer.json()["refusal"]["message"]


def test_a_draft_that_cites_only_in_its_reference_section_is_told_so(project, client):
    text = "# D\n\nText.\n\n## References\n\n1. [@sample_dt_overview_2024]\n"
    (project / SURVEY).write_text(text, encoding="utf-8")
    answer = confirm(client, REFERENCES, {"draft": SURVEY})
    assert answer.status_code == 422
    said = answer.json()["refusal"]["message"]
    assert "cites no paper outside its reference section, so" in said


def test_acronyms_apply_answers_with_the_cores_payload(project, client):
    answer = confirmed(client, "/api/draft/dossier/acronyms-suggest/apply", {"draft": SURVEY})
    assert answer.status_code == 200, answer.text
    assert answer.json()["payload"]["apply"] is True


def test_restore_lists_what_it_overwrites_snapshots_each_draft_and_gates_it(project, client):
    archive = build_dossier_export(["dt-overview/survey"])["archive"]
    name = archive.rsplit("/", 1)[-1]
    (project / SURVEY).write_text("# Changed since the export\n", encoding="utf-8")
    said = confirm(client, "/api/draft/dossier/restore/force", {"archive": name}).json()
    assert said["snapshot"] is True
    assert any(SURVEY in detail for detail in said["details"])
    answer = confirmed(client, "/api/draft/dossier/restore/force", {"archive": name})
    assert answer.status_code == 200, answer.text
    found = answer.json()
    assert found["payload"]["performed"] is True
    assert found["snapshot"].startswith("webapp-restore-2")
    assert [file["path"] for file in found["gate"]["files"]][0].endswith("survey.md")
    assert (project / SURVEY).read_text("utf-8") != "# Changed since the export\n"
    assert snapshots.list_versions(project / SURVEY)[-1].label == found["snapshot"]


def test_a_restore_is_confirmed_in_a_child_but_never_written_in_one_that_a_stop_would_end_half_way(
    project, client, monkeypatch
):
    archive = build_dossier_export(["dt-overview/survey"])["archive"].rsplit("/", 1)[-1]
    spares, ran = client.app.app.state.spares, []
    run = spares.run
    monkeypatch.setattr(spares, "run", lambda fn, kw: ran.append(fn.__name__) or run(fn, kw))
    body = {"archive": archive}
    assert confirmed(client, "/api/draft/dossier/restore/force", body).status_code == 200
    assert ran == ["asked"]


def test_a_restores_confirmation_names_each_file_and_the_journals_it_joins(project):
    person_step(project / SURVEY)
    archive = build_dossier_export(["dt-overview/survey"])["archive"]
    home, path = project_authored.__name__, "/api/draft/dossier/restore/force"
    said = _authored.asked(home, path, {"archive": archive, "force": True})
    assert "Authorship journals keep every line they have here." in said["text"]
    assert f"It overwrites {SURVEY}." in said["details"]
    assert said["snapshot"] is True


def test_the_first_look_at_a_backup_leaves_its_token_log_to_the_child(project, client, monkeypatch):
    archive = build_dossier_export(["dt-overview/survey"])["archive"]
    planned = []
    monkeypatch.setattr(_tokens, "plan", lambda *read: planned.append(read))
    body = {"archive": archive.rsplit("/", 1)[-1]}
    assert confirm(client, "/api/draft/dossier/restore/force", body).status_code == 200
    assert planned == []


RESTORE = "/api/draft/dossier/restore/force"


@pytest.mark.skipif(sys.platform != "linux", reason="a name's limit is in bytes there")
@pytest.mark.parametrize(
    "name, told",
    [
        ("é" * 200 + ".md", "... is too long a name for a file. Refusing the whole archive."),
        ("/".join(["y" * 200] * 20), " is too long a path for this disk. Nothing was restored."),
    ],
)
def test_a_name_this_disk_cannot_hold_is_refused_at_the_confirmation(project, client, name, told):
    tar_of(project / "drafts-x.tar.gz", f"drafts/{name}")
    answer = confirm(client, RESTORE, {"archive": "drafts-x.tar.gz"})
    assert answer.status_code == 422
    assert answer.json()["refusal"]["message"].endswith(told)


def test_a_file_in_the_way_is_refused_at_the_first_look(project, client, monkeypatch):
    monkeypatch.setattr(client.app.app.state.spares, "run", lambda *_: pytest.fail("a child ran"))
    (project / "content/drafts/z").mkdir()
    tar_of(project / "drafts-x.tar.gz", "drafts/z")
    answer = confirm(client, RESTORE, {"archive": "drafts-x.tar.gz"})
    assert "content/drafts/z is a folder here" in answer.json()["refusal"]["message"]


def test_restoring_a_cut_off_backup_is_refused_at_its_confirmation(project, client):
    archive = project / build_dossier_export(["dt-overview/survey"])["archive"]
    cut(archive)
    answer = confirm(client, "/api/draft/dossier/restore/force", {"archive": archive.name})
    assert answer.status_code == 422
    assert answer.json()["refusal"]["message"].startswith("The archive cannot be read")


def test_restoring_a_backup_that_has_gone_says_so(project, client):
    answer = confirm(client, "/api/draft/dossier/restore/force", {"archive": "drafts-x.tar.gz"})
    assert answer.status_code == 404


def test_restore_says_an_authorship_journal_loses_no_line(project, client):
    person_step(project / SURVEY)
    archive = build_dossier_export(["dt-overview/survey"])["archive"].rsplit("/", 1)[-1]
    (journal,) = journal_files(project / SURVEY)
    held = journal.read_bytes()
    said = confirm(client, "/api/draft/dossier/restore/force", {"archive": archive}).json()
    assert "Authorship journals keep every line they have here." in str(said)
    assert not any("journal" in detail for detail in said["details"])
    answer = confirmed(client, "/api/draft/dossier/restore/force", {"archive": archive})
    assert len(answer.json()["payload"]["joined"]) == 1
    assert journal.read_bytes().startswith(held)


def test_rollback_says_what_it_writes_takes_its_own_safety_snapshot_and_gates(project, client):
    held = (project / SURVEY).read_text("utf-8")
    build_dossier_snapshot(str(project / SURVEY), "sent")
    (project / SURVEY).write_text("# Rewritten since\n", encoding="utf-8")
    body = {"draft": SURVEY, "version": "sent"}
    said = confirm(client, "/api/draft/dossier/rollback/force", body).json()
    assert said["title"] == "Roll back the draft?"
    assert said["snapshot"] is False
    assert any(SURVEY in detail for detail in said["details"])
    assert any("before-rollback" in detail for detail in said["details"])
    answer = confirmed(client, "/api/draft/dossier/rollback/force", body)
    assert answer.status_code == 200, answer.text
    found = answer.json()
    assert found["payload"]["performed"] is True
    assert "-before-rollback-" in found["payload"]["saved_as"]
    assert found["snapshot"] is None
    assert [file["path"] for file in found["gate"]["files"]][0].endswith("survey.md")
    assert (project / SURVEY).read_text("utf-8") == held


def test_rollback_to_a_version_with_no_dossier_is_refused_and_writes_nothing(project, client):
    plain = _versions.take(project / SURVEY, trigger="manual", label="plain")
    count = len(snapshots.list_versions(project / SURVEY))
    body = {"draft": SURVEY, "version": plain.label}
    said = confirm(client, "/api/draft/dossier/rollback/force", body)
    assert said.status_code == 422, said.text
    assert "holds no dossier" in said.text
    assert len(snapshots.list_versions(project / SURVEY)) == count


def test_a_refusal_the_watched_files_meet_first_reads_as_the_confirmations_own(project):
    plain = _versions.take(project / SURVEY, trigger="manual", label="plain")
    path = "/api/draft/dossier/rollback/force"
    route = next(route for route in draft_authored.ROUTES if route.path == path)
    arguments = route.arguments(route.body(draft=SURVEY, version="plain"))
    told = []
    for act in (route.confirm, route.watch, lambda asked: _authored.confirming(route, asked)):
        with pytest.raises(snapshots.VersionError) as refused:
            act(arguments)
        told.append(str(refused.value))
    said = f"{plain.path.name} holds no dossier, so it cannot be rolled back to."
    assert told == [said] * 3


@pytest.mark.parametrize(
    "archive", ["content/drafts-a.tar.gz", "notes.tar.gz", "../drafts-a.tar.gz"]
)
def test_an_archive_that_is_not_a_root_export_is_403(project, client, archive):
    assert (
        confirm(client, "/api/draft/dossier/restore/force", {"archive": archive}).status_code == 403
    )


@pytest.mark.parametrize(
    "route, body",
    [
        ("/api/draft/retrieve/search/log", {"query": "drift", "log": SURVEY, "k": 2}),
        ("/api/draft/retrieve/evidence/log", {"query": "twin", "citekey": OVERVIEW, "log": SURVEY}),
    ],
)
def test_a_logged_retrieval_is_logged_in_the_drafts_dossier(project, client, route, body):
    retrieval = dossier_dir(project / SURVEY) / "retrieval.md"
    before = retrieval.read_text("utf-8") if retrieval.is_file() else ""
    answer = confirmed(client, route, body)
    assert answer.status_code == 200, answer.text
    assert answer.json()["payload"]["logged"]
    assert len(retrieval.read_text("utf-8")) > len(before)


def test_spec_init_starts_a_book_and_refuses_an_existing_spec(project, client):
    fresh = "content/drafts/fresh-book"
    answer = confirmed(client, "/api/draft/spec/init", {"book": fresh, "title": "Fresh"})
    assert answer.status_code == 200, answer.text
    assert spec_path(project / fresh).is_file()
    assert confirmed(client, "/api/draft/spec/init", {"book": BOOK}).status_code == 409


def test_spec_seed_answers_as_the_core_does(project, client):
    answer = confirmed(client, "/api/draft/spec/seed", {"book": BOOK, "genre": "textbook-chapter"})
    assert answer.status_code in (200, 409), answer.text
    if answer.status_code == 200:
        assert answer.json()["payload"]["dry_run"] is False


SPEC = "/api/draft/spec/write"


def _outline(project):
    return spec_path(project / BOOK).read_text("utf-8")


def test_an_outline_is_saved_after_a_confirmation_that_says_it_does_not_sign(project, client):
    edited = _outline(project).replace("# ", "# Edited ", 1)
    body = {"book": BOOK, "text": edited}
    said = confirm(client, SPEC, body).json()
    assert said["title"] == "Save the outline?"
    assert "does not sign" in said["text"] and BOOK in said["text"]
    assert str(project) not in said["text"]
    answer = confirmed(client, SPEC, body)
    assert answer.status_code == 200, answer.text
    assert _outline(project) == edited
    assert answer.json()["payload"]["state"] == "changed"


def test_an_outline_that_does_not_parse_is_409_and_writes_nothing(project, client):
    before = _outline(project)
    answer = confirmed(client, SPEC, {"book": BOOK, "text": "# Book\n\n## Part I\n"})
    assert answer.status_code == 409 and "[spec]" in answer.text
    assert _outline(project) == before


def test_an_outline_read_at_another_digest_is_409_and_writes_nothing(project, client):
    before = _outline(project)
    answer = confirmed(client, SPEC, {"book": BOOK, "text": before + "\n", "base": "0" * 12})
    assert answer.status_code == 409 and "changed since it was read" in answer.text
    assert _outline(project) == before


def _expect(client, route, body):
    return confirm(client, route, body).json()["expect"]


def _post(client, route, body, expect):
    return client.post(route, json={**body, "expect": expect}, headers=HEADERS)


def test_an_expect_confirmed_for_one_outline_does_not_write_another(project, client):
    before = _outline(project)
    expect = _expect(client, SPEC, {"book": BOOK, "text": before.replace("# ", "# A ", 1)})
    answer = _post(client, SPEC, {"book": BOOK, "text": before.replace("# ", "# B ", 1)}, expect)
    assert answer.status_code == 409
    assert answer.json()["refusal"]["message"] == _authored.CHANGED
    assert _outline(project) == before


def test_an_expect_confirmed_for_a_write_does_not_sign(project, client):
    signed = signoff_path(project / BOOK)
    before = signed.read_bytes() if signed.exists() else None
    expect = _expect(client, SPEC, {"book": BOOK, "text": _outline(project) + "\n"})
    answer = _post(client, "/api/draft/spec/sign", {"book": BOOK, "by": "Someone"}, expect)
    assert answer.status_code == 409
    assert (signed.read_bytes() if signed.exists() else None) == before


def test_the_same_body_in_another_key_order_keeps_its_expect(project, client):
    edited = _outline(project).replace("# ", "# Edited ", 1)
    expect = _expect(client, SPEC, {"book": BOOK, "text": edited})
    answer = client.post(
        SPEC, json={"expect": expect, "text": edited, "book": BOOK}, headers=HEADERS
    )
    assert answer.status_code == 200, answer.text
    assert _outline(project) == edited


def test_an_outline_changed_after_its_confirmation_is_still_409(project, client):
    body = {"book": BOOK, "text": _outline(project).replace("# ", "# Edited ", 1)}
    expect = _expect(client, SPEC, body)
    spec_path(project / BOOK).write_text(_outline(project) + "\nMoved.\n", encoding="utf-8")
    moved = _outline(project)
    answer = _post(client, SPEC, body, expect)
    assert answer.status_code == 409
    assert _outline(project) == moved


@pytest.mark.parametrize(
    "body",
    [
        {"book": "content/drafts/../x", "text": "t"},
        {"book": BOOK, "text": "t", "base": "not-a-digest"},
        {"book": BOOK, "text": "t" * 1_000_001},
        {"book": BOOK},
    ],
)
def test_a_malformed_outline_write_is_refused_before_the_core(project, client, body):
    assert confirm(client, SPEC, body).status_code in (403, 413, 422)


def test_a_summary_is_written_for_its_paper(project, client):
    answer = confirmed(
        client, "/api/draft/tldr/write", {"citekey": OVERVIEW, "summary": "Twins close the loop."}
    )
    assert answer.status_code == 200, answer.text
    assert "Twins close the loop." in sidecar_path(OVERVIEW).read_text("utf-8")
    assert (
        confirm(client, "/api/draft/tldr/write", {"citekey": OVERVIEW, "summary": ""}).status_code
        == 422
    )


def test_an_unknown_finding_is_the_agendas_own_refusal(project, client):
    answer = confirmed(
        client, "/api/review/agenda/accept", {"draft": SURVEY, "accept": ["no-such-id"]}
    )
    assert answer.status_code >= 400
    assert answer.json()["refusal"]["message"]


def test_a_new_figure_is_drawn_once_and_synced(project, client):
    body = {"figures_dir": FIGURES, "name": "flow", "layout": layout_names()[0]}
    drawn = confirmed(client, "/api/figure/new", body)
    assert drawn.status_code == 200, drawn.text
    assert (project / FIGURES / "flow.tex").is_file()
    assert confirmed(client, "/api/figure/new", body).status_code >= 400
    synced = confirmed(client, "/api/figure/sync/write", {"paths": [f"{FIGURES}/flow.tex"]})
    assert synced.status_code == 200, synced.text
    assert synced.json()["payload"]["check"] is False


@pytest.mark.parametrize(
    "route, body, status",
    [
        ("/api/figure/sync/write", {"paths": []}, 422),
        ("/api/figure/sync/write", {"paths": [SURVEY]}, 422),
        (
            "/api/figure/new",
            {"figures_dir": "content/drafts/dt-overview", "name": "a", "layout": layout_names()[0]},
            403,
        ),
        (
            "/api/figure/new",
            {"figures_dir": FIGURES, "name": "../a", "layout": layout_names()[0]},
            422,
        ),
    ],
)
def test_a_figure_path_outside_a_figures_folder_is_refused(project, client, route, body, status):
    assert confirm(client, route, body).status_code == status


def test_the_acronyms_file_is_watched(project, client):
    expect = confirm(client, "/api/draft/dossier/acronyms-suggest/apply", {"draft": SURVEY}).json()[
        "expect"
    ]
    config.ACRONYMS_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.ACRONYMS_PATH.write_text('[acronyms]\nDT = "digital twin"\n', encoding="utf-8")
    body = {"draft": SURVEY, "expect": expect}
    assert (
        client.post(
            "/api/draft/dossier/acronyms-suggest/apply", json=body, headers=HEADERS
        ).status_code
        == 409
    )


def test_rollback_confirmation_says_what_it_creates_overwrites_and_leaves(project, client):
    build_dossier_snapshot(str(project / SURVEY), "sent")
    dossier = dossier_dir(project / SURVEY)
    (dossier / "steering.md").unlink()
    (dossier / "made-since.md").write_text("# New\n", encoding="utf-8")
    said = confirm(
        client, "/api/draft/dossier/rollback/force", {"draft": SURVEY, "version": "sent"}
    ).json()["details"]
    survey = "content/dossiers/dt-overview/survey"
    assert f"It creates {survey}/steering.md." in said
    assert f"It overwrites {survey}/scope.md." in said
    assert f"It leaves {survey}/made-since.md." in said
    assert not any("overwrites" in line and "steering.md" in line for line in said)


def test_an_unrecorded_finding_cannot_be_unaccepted(project, client):
    answer = confirmed(
        client, "/api/review/agenda/unaccept", {"draft": SURVEY, "unaccept": ["no-such-id"]}
    )
    assert answer.status_code >= 400
    assert "acceptance record" in answer.json()["refusal"]["message"]


def test_a_restore_over_a_dossier_whose_draft_is_gone_saves_it_first_and_it_comes_back(
    project, client
):
    archive = build_dossier_export(["dt-overview/survey"])["archive"].rsplit("/", 1)[-1]
    folder = dossier_dir(project / SURVEY)
    (folder / "evidence.md").write_bytes(b"## Written since\r\n")
    (project / SURVEY).unlink()
    before = {path.name: path.read_bytes() for path in folder.iterdir() if path.is_file()}
    planned = (
        "What is here now of dt-overview/survey is saved first, in a new backup file in the "
        "project folder."
    )
    assert confirm(client, RESTORE, {"archive": archive}).json()["details"][0] == planned
    assert len(list(project.glob("drafts-*"))) == 1
    found = confirmed(client, RESTORE, {"archive": archive}).json()
    saved = found["payload"]["saved"]
    assert saved.startswith("drafts-before-restore-")
    assert any(saved in note for note in found["payload"]["notes"])
    assert found["snapshot"] is None
    listed = client.get(f"/api/draft/dossier/backups?draft={SURVEY}", headers=HEADERS).json()
    assert {each["archive"]: each["holds"] for each in listed["backups"]}[
        saved
    ] == "no drafts, files of 1 dossier"
    assert confirmed(client, RESTORE, {"archive": saved}).status_code == 200
    assert {path.name: path.read_bytes() for path in folder.iterdir() if path.is_file()} == before


def test_a_restore_over_a_draft_keeps_its_snapshot_and_makes_no_second_copy(project, client):
    archive = build_dossier_export(["dt-overview/survey"])["archive"].rsplit("/", 1)[-1]
    found = confirmed(client, RESTORE, {"archive": archive}).json()
    assert (found["payload"]["saved"], len(list(project.glob("drafts-*")))) == (None, 1)
    assert found["snapshot"].startswith("webapp-restore-2")
