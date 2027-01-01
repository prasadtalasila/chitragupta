import io
import json
import shlex
import sys
from datetime import datetime

import pytest

from chitragupta.core.draft import snapshots
from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.cli.draft import spec as spec_cli
from chitragupta.cli.draft import style_notes as style_notes_cli
from chitragupta.cli.draft import tldr as tldr_cli
from chitragupta.cli.draft import unit as unit_cli
from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import authorship, dossier
from chitragupta.core.draft.style import profile as style_profile
from chitragupta.core.draft.authorship import _store
from chitragupta.core.draft.dossier import _rollback, _versions
from chitragupta.core.draft.style import learnt
from chitragupta.core.draft.spec._commands import build_spec_sign
from tests.cli._authored import Written, assert_refusal_twin
from tests.cli._same_dict import assert_same_dict
from tests.conftest import add_item
from tests.fixed_day import fix_every_day
from tests.kits.book import SPEC_TWO_CHAPTERS, UNIT_SPEC, write_unit_draft
from tests.kits.draft import prune_fixture

BOOK_SPEC = UNIT_SPEC

ENVELOPE = ["verb", "command", "version"]

LABEL = "a 'pass'"


class _Frozen(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 1, 9, 30, 0)


@pytest.fixture(autouse=True)
def _one_day(monkeypatch):
    fix_every_day(monkeypatch)


@pytest.fixture
def frozen(monkeypatch):
    monkeypatch.setattr(_versions, "datetime", _Frozen)
    monkeypatch.setattr(_store, "datetime", _Frozen)
    monkeypatch.setattr(_store, "_entry_id", lambda: "e1")


@pytest.fixture
def written(isolated_config):
    return lambda: Written(isolated_config.CONTENT_DIR.parent)


def _q(path):
    return shlex.quote(str(path))


def _keys(document, *payload):
    assert list(document) == [*ENVELOPE, *payload, "notes"]


def _record(capsys, written, feed=None):
    capsys.readouterr()
    record = written()
    if feed is not None:
        text_mode_between = record.between

        def between():
            text_mode_between()
            feed()

        record.between = between
    return record


class TestDossier:
    def test_init_prints_what_it_created_and_writes_what_its_text_run_wrote(
        self, dossier_draft, capsys, written
    ):
        argv = [str(dossier_draft), "--genre", "survey", "--outline"]
        record = _record(capsys, written)
        document = assert_same_dict("draft dossier init", argv, capsys, between=record.between)
        changed = record.changed()
        _keys(
            document,
            "dossier",
            "created",
            "fingerprinted",
            "ledger",
            "style",
            "language_set",
            "draft_created",
            "figure_conventions",
            "stage",
        )
        assert document["command"] == (
            f"python -m chitragupta.draft dossier init {_q(dossier_draft)} "
            "--genre survey --outline --json"
        )
        assert "outline.md" in document["created"] and document["notes"] == []
        assert any(name.endswith("/scope.md") for name in changed)

    def test_init_of_a_complete_dossier_creates_nothing(self, dossier_draft, capsys, written):
        dossier.init(dossier_draft, "survey")
        argv = [str(dossier_draft), "--genre", "survey"]
        record = _record(capsys, written)
        document = assert_same_dict("draft dossier init", argv, capsys, between=record.between)
        changed = record.changed()
        assert (document["created"], changed) == ([], [])

    def test_mark_revision_and_snapshot_write_the_same_bytes_in_either_mode(
        self, dossier_draft, frozen, capsys, written
    ):
        dossier.init(dossier_draft, "survey")
        record = _record(capsys, written)
        marked = assert_same_dict(
            "draft dossier mark-revision",
            [str(dossier_draft), "--label", LABEL],
            capsys,
            between=record.between,
        )
        changed = record.changed()
        _keys(marked, "path", "label")
        assert marked["command"] == (
            f"python -m chitragupta.draft dossier mark-revision {_q(dossier_draft)} "
            f"--label {shlex.quote(LABEL)} --json"
        )
        assert any("versions" in name for name in changed)
        record = _record(capsys, written)
        bare = assert_same_dict(
            "draft dossier mark-revision", [str(dossier_draft)], capsys, between=record.between
        )
        record.changed()
        assert bare["command"].endswith(f"mark-revision {_q(dossier_draft)} --json")
        dossier_draft.write_text("# Changed\n", encoding="utf-8")
        record = _record(capsys, written)
        snapped = assert_same_dict(
            "draft dossier snapshot",
            [str(dossier_draft), "--label", "to supervisor"],
            capsys,
            between=record.between,
        )
        changed = record.changed()
        _keys(snapped, "draft", "snapshot", "number", "label", "taken", "said")
        assert snapped["label"] == "to supervisor" and snapped["taken"] and changed
        skipped = assert_same_dict(
            "draft dossier snapshot", [str(dossier_draft), "--label", "again"], capsys
        )
        assert (skipped["label"], skipped["taken"]) == ("to supervisor", False)

    def test_a_snapshot_the_store_refuses_writes_nothing(self, dossier_draft, capsys, written):
        dossier.init(dossier_draft, "survey")
        dossier_cli.main(["snapshot", str(dossier_draft), "--label", "once"])
        argv = ["snapshot", str(dossier_draft), "--label", "once"]
        assert_refusal_twin(
            dossier_cli.main, argv, capsys, written(), "draft dossier snapshot", "refused", 1
        )

    def test_mark_revisions_warning_is_a_note_under_json(
        self, dossier_draft, capsys, written, monkeypatch
    ):
        dossier.init(dossier_draft, "survey")

        def broken(*_args, **_kwargs):
            raise snapshots.VersionError("planted")

        monkeypatch.setattr("chitragupta.core.draft.dossier._retrieval.take", broken)
        record = written()
        argv = ["mark-revision", str(dossier_draft)]
        assert dossier_cli.main(argv) == 0
        text = capsys.readouterr()
        record.between()
        assert dossier_cli.main([*argv, "--json"]) == 0
        captured = capsys.readouterr()
        assert dossier_cli.RENDERS["mark-revision"](json.loads(captured.out)) == text.out
        assert json.loads(captured.out)["notes"] == ["[warning] planted; no snapshot taken"]
        assert captured.err == text.err
        record.changed()

    def test_stamp_prints_the_digest_it_recorded(self, dossier_draft, capsys, written):
        dossier.init(dossier_draft, "survey")
        record = _record(capsys, written)
        document = assert_same_dict(
            "draft dossier stamp", [str(dossier_draft)], capsys, between=record.between
        )
        changed = record.changed()
        _keys(document, "draft", "digest", "stage", "results_left", "said")
        assert document["digest"] and [name.rsplit("/", 1)[-1] for name in changed] == ["scope.md"]

    def test_skeleton_prints_the_outline_it_wrote_and_writes_only_it(
        self, dossier_draft, capsys, written
    ):
        dossier.init(dossier_draft, "survey")
        record = _record(capsys, written)
        document = assert_same_dict(
            "draft dossier skeleton", [str(dossier_draft)], capsys, between=record.between
        )
        changed = record.changed()
        _keys(document, "draft", "outline", "title", "sections")
        assert [name.rsplit("/", 1)[-1] for name in changed] == ["outline.md"]

    def test_declare_author_prints_what_it_declared_and_writes_the_journal_only(
        self, dossier_draft, capsys, written, frozen
    ):
        dossier.init(dossier_draft, "survey")
        dossier_draft.write_text("one two three four\n", encoding="utf-8")
        authorship.person_step(dossier_draft)
        argv = [str(dossier_draft), "--author", "agents"]
        record = _record(capsys, written)
        document = assert_same_dict(
            "draft dossier declare-author", argv, capsys, between=record.between
        )
        changed = record.changed()
        _keys(document, "draft", "author", "snapshot", "units", "steps")
        assert document["command"] == (
            f"python -m chitragupta.draft dossier declare-author {_q(dossier_draft)} "
            "--author agents --json"
        )
        assert (document["units"], document["steps"]) == (4, 1)
        assert changed and all("/authorship/" in name for name in changed)

    @pytest.mark.parametrize(
        "flags", [[], ["--apply"], ["--citekey", "cut_2023", "--citekey", "kept_2024", "--apply"]]
    )
    def test_prune_prints_each_outcome_and_prunes_the_same_bytes(
        self, dossier_draft, flags, capsys, written
    ):
        prune_fixture(dossier_draft)
        record = _record(capsys, written)
        document = assert_same_dict(
            "draft dossier prune", [str(dossier_draft), *flags], capsys, between=record.between
        )
        changed = record.changed()
        _keys(document, "draft", "apply", "results", "said")
        assert document["command"] == shlex.join(
            ["python", "-m", "chitragupta.draft", "dossier", "prune", str(dossier_draft)]
            + [w for w in flags if w != "--apply"]
            + [w for w in flags if w == "--apply"]
            + ["--json"]
        )
        assert changed == [] or flags[-1:] == ["--apply"]

    def test_prune_applied_once_writes_evidence_the_same_way(self, dossier_draft, capsys, written):
        prune_fixture(dossier_draft)
        argv = [str(dossier_draft), "--apply"]
        record = _record(capsys, written)
        document = assert_same_dict("draft dossier prune", argv, capsys, between=record.between)
        changed = record.changed()
        assert document["apply"] is True
        assert [name.rsplit("/", 1)[-1] for name in changed] == ["evidence.md"]

    def test_set_language_records_the_tag(self, dossier_draft, capsys, written):
        dossier.init(dossier_draft, "survey")
        argv = [str(dossier_draft), "en-GB"]
        record = _record(capsys, written)
        document = assert_same_dict(
            "draft dossier set-language", argv, capsys, between=record.between
        )
        changed = record.changed()
        _keys(document, "language", "scope")
        assert document["command"].endswith(f"set-language {_q(dossier_draft)} en-GB --json")
        assert [name.rsplit("/", 1)[-1] for name in changed] == ["scope.md"]

    @pytest.mark.parametrize("asked, card", [("ece-me", "ece-me"), ("--none", None)])
    def test_set_card_records_it_or_takes_it_off(self, dossier_draft, capsys, written, asked, card):
        dossier.init(dossier_draft, "survey")
        if card is None:
            dossier_cli.main(["set-card", str(dossier_draft), "cs"])
            capsys.readouterr()
        record = _record(capsys, written)
        document = assert_same_dict(
            "draft dossier set-card", [str(dossier_draft), asked], capsys, between=record.between
        )
        _keys(document, "card", "scope")
        assert document["card"] == card
        assert document["command"].endswith(f"set-card {_q(dossier_draft)} {asked} --json")
        assert [name.rsplit("/", 1)[-1] for name in record.changed()] == ["scope.md"]

    def test_style_prints_the_rows_it_wrote(self, dossier_draft, capsys, written, monkeypatch):
        add_item("sample_dt_sync_2023")
        monkeypatch.setattr(style_profile, "paper_blocks", lambda con, key: [])
        monkeypatch.setattr(
            style_profile,
            "measure",
            lambda blocks: style_profile.Measures(20.0, 0.1, 30, 1, "sentence", {}, {}),
        )
        monkeypatch.setattr(learnt, "_vale_version", lambda: "Vale 3.26.0, vendored detectors")
        argv = [str(dossier_draft), "--from", "sample_dt_sync_2023"]
        dossier.init(dossier_draft, "survey")
        assert dossier_cli.main(["style", *argv]) == 0
        style = dossier.dossier_dir(dossier_draft) / "style.md"
        style.write_text(
            style.read_text(encoding="utf-8").replace(
                "| avg-sentence-words | - | - |", "| avg-sentence-words | 10.0 | 30.0 |"
            ),
            encoding="utf-8",
        )
        record = _record(capsys, written)
        document = assert_same_dict("draft dossier style", argv, capsys, between=record.between)
        assert document["edited"][0].startswith("avg-sentence-words: kept your low 10.0")
        _keys(
            document,
            *("path", "source", "papers", "chosen", "rows", "observed", "conflicts"),
            *("edited", "check", "copied", "note_states", "unreadable"),
        )
        assert record.changed() == []

    def test_style_check_prints_findings_and_writes_nothing(
        self, dossier_draft, capsys, written, monkeypatch
    ):
        key = "sample_dt_sync_2023"
        add_item(key, "Clock drift between the physical asset and its twin grows slowly.")
        con = ledger.connect()
        con.execute("UPDATE items SET pdf_hash = 'h' WHERE citekey = ?", (key,))
        con.commit()
        con.close()
        monkeypatch.setattr(style_profile, "paper_blocks", lambda con, key: [])
        monkeypatch.setattr(
            style_profile,
            "measure",
            lambda blocks: style_profile.Measures(20.0, 0.1, 30, 1, "sentence", {}, {}),
        )
        monkeypatch.setattr(learnt, "_vale_version", lambda: "Vale 3.26.0, vendored detectors")
        dossier.init(dossier_draft, "survey")
        assert dossier_cli.main(["style", str(dossier_draft), "--from", key]) == 0
        style = dossier.dossier_dir(dossier_draft) / "style.md"
        style.write_text(
            style.read_text(encoding="utf-8").replace(
                "## Observed\n",
                "## Observed\n\nClock drift between the physical asset and its twin grows.\n",
                1,
            ),
            encoding="utf-8",
        )
        record = _record(capsys, written)
        argv = [str(dossier_draft), "--check"]
        document = assert_same_dict("draft dossier style", argv, capsys, between=record.between)
        assert document["check"] is True
        assert document["note_states"] == {key: "missing"}
        assert list(document["copied"]) == [key]
        assert all(name.startswith("content/overlap/") for name in record.changed())
        assert dossier_cli.main(["style", *argv]) == 0
        out = capsys.readouterr().out
        assert f"[copied] {key}: clock drift between the physical asset and its twin" in out
        assert f"[note missing] {key}" in out

    def test_style_check_prints_an_unreadable_conflict_and_exits_1(
        self, dossier_draft, capsys, monkeypatch
    ):
        key = "sample_dt_sync_2023"
        add_item(key)
        monkeypatch.setattr(style_profile, "paper_blocks", lambda con, key: [])
        monkeypatch.setattr(
            style_profile,
            "measure",
            lambda blocks: style_profile.Measures(20.0, 0.1, 30, 1, "sentence", {}, {}),
        )
        monkeypatch.setattr(learnt, "_vale_version", lambda: "Vale 3.26.0, vendored detectors")
        dossier.init(dossier_draft, "survey")
        assert dossier_cli.main(["style", str(dossier_draft), "--from", key]) == 0
        argv = [str(dossier_draft), "--check"]
        assert dossier_cli.main(["style", *argv]) == 0
        with (dossier.dossier_dir(dossier_draft) / "style.md").open("a", encoding="utf-8") as file:
            file.write("stray\n")
        capsys.readouterr()
        document = assert_same_dict("draft dossier style", argv, capsys)
        (line,) = document["unreadable"]
        assert dossier_cli.main(["style", *argv]) == 1
        out = capsys.readouterr().out
        assert f"  [unreadable] {line}\n" in out
        assert f"[note missing] {key}" in out

    @pytest.mark.parametrize("force", [[], ["--force"]])
    def test_restore_plans_or_writes_the_same_files(
        self, dossier_draft, force, tmp_path, capsys, written
    ):
        archive = tmp_path / "b.tar.gz"
        dossier.init(dossier_draft, "survey")
        dossier.export([], archive)
        dossier.dossier_dir(dossier_draft).joinpath("scope.md").write_text("x\n", encoding="utf-8")
        argv = [str(archive), *force]
        record = _record(capsys, written)
        document = assert_same_dict("draft dossier restore", argv, capsys, between=record.between)
        changed = record.changed()
        _keys(
            document,
            "archive",
            "content_dir",
            "performed",
            "saved",
            "new",
            "overwrite",
            "joined",
            "tokens_add",
            "tokens_present",
        )
        assert document["command"] == (
            f"python -m chitragupta.draft dossier restore {_q(archive)} {' '.join(force)}".rstrip()
            + " --json"
        )
        assert document["performed"] is bool(force)
        assert bool(changed) is bool(force)

    @pytest.mark.parametrize("force", [[], ["--force"]])
    def test_rollback_plans_or_writes_the_same_files(
        self, dossier_draft, force, frozen, capsys, written, monkeypatch
    ):
        monkeypatch.setattr(_rollback, "_label", lambda kind, _moment, prefix: f"{prefix}{kind}-1")
        dossier.init(dossier_draft, "survey")
        dossier.dossier_dir(dossier_draft).joinpath("scope.md").write_text("x\n", encoding="utf-8")
        dossier_cli.main(["snapshot", str(dossier_draft), "--label", "kept"])
        capsys.readouterr()
        dossier_draft.write_text("# changed\n", encoding="utf-8")
        argv = [str(dossier_draft), "kept", *force]
        record = _record(capsys, written)
        document = assert_same_dict("draft dossier rollback", argv, capsys, between=record.between)
        changed = record.changed()
        _keys(document, "draft", "snapshot", "performed", "restore", "left", "saved_as")
        assert document["command"] == (
            f"python -m chitragupta.draft dossier rollback {_q(dossier_draft)} kept "
            f"{' '.join(force)}".rstrip()
            + " --json"
        )
        assert document["performed"] is bool(force)
        assert bool(changed) is bool(force)

    @pytest.mark.parametrize(
        "argv, verb, reason",
        [
            (["init", "{s}", "--genre", "survey"], "draft dossier init", "refused"),
            (["mark-revision", "{s}"], "draft dossier mark-revision", "refused"),
            (["snapshot", "nowhere.md", "--label", "x"], "draft dossier snapshot", "not_found"),
            (["stamp", "nowhere.md"], "draft dossier stamp", "not_found"),
            (["stamp", "{d}"], "draft dossier stamp", "not_found"),
            (["stamp", "{s}"], "draft dossier stamp", "refused"),
            (["skeleton", "nowhere.md"], "draft dossier skeleton", "not_found"),
            (["skeleton", "{d}"], "draft dossier skeleton", "not_found"),
            (["skeleton", "{s}"], "draft dossier skeleton", "refused"),
            (["prune", "nowhere.md"], "draft dossier prune", "not_found"),
            (["prune", "{s}"], "draft dossier prune", "refused"),
            (["set-language", "{d}", "en-GB"], "draft dossier set-language", "not_found"),
            (["set-language", "{d}", "nonsense!"], "draft dossier set-language", "refused"),
            (["set-language", "{s}", "en-GB"], "draft dossier set-language", "refused"),
            (["set-card", "{d}", "ece-me"], "draft dossier set-card", "not_found"),
            (["set-card", "{s}", "ece-me"], "draft dossier set-card", "refused"),
            (["style", "{d}"], "draft dossier style", "refused"),
            (["style", "{d}", "--check"], "draft dossier style", "not_found"),
            (
                ["style", "{s}", "--check", "--from", "sample_dt_sync_2023"],
                "draft dossier style",
                "refused",
            ),
            (["style", "{s}", "--from", "nope_1"], "draft dossier style", "refused"),
            (["restore", "nope.tar.gz"], "draft dossier restore", "not_found"),
            (["restore", "{d}"], "draft dossier restore", "refused"),
            (["rollback", "nowhere.md", "1"], "draft dossier rollback", "not_found"),
            (["rollback", "{d}", "1"], "draft dossier rollback", "refused"),
        ],
    )
    def test_each_refusal_is_one_document_and_its_sentence_moves_to_stderr(
        self, dossier_draft, tmp_path, capsys, written, argv, verb, reason
    ):
        stray = tmp_path / "stray.md"
        stray.write_text("# x\n", encoding="utf-8")
        argv = [a.format(d=dossier_draft, s=stray) for a in argv]
        _, text = assert_refusal_twin(dossier_cli.main, argv, capsys, written(), verb, reason, 1)
        assert text.out == "" or verb in ("draft dossier stamp", "draft dossier prune")


@pytest.fixture
def signed(book, example_ledger):
    build_spec_sign(str(book))
    return book


class TestBook:
    def test_init_prints_what_it_wrote_and_writes_the_same_outline(
        self, isolated_config, capsys, written
    ):
        book = isolated_config.DRAFTS_DIR / "twins"
        argv = [str(book), "--title", "Twins", "--author", "A. Author"]
        record = _record(capsys, written)
        document = assert_same_dict("draft spec init", argv, capsys, between=record.between)
        changed = record.changed()
        _keys(document, "path", "book", "scaffolded")
        assert document["command"] == (
            f"python -m chitragupta.draft spec init {_q(book)} --title Twins "
            "--author 'A. Author' --json"
        )
        assert any(name.endswith("/spec.md") for name in changed)

    def test_sign_prints_its_breakdown_in_outline_order(self, book, capsys, written):
        record = _record(capsys, written)
        document = assert_same_dict(
            "draft spec sign", [str(book), "--by", "A. Reviewer"], capsys, between=record.between
        )
        changed = record.changed()
        _keys(document, "breakdown", "digest", "path", "stamped")
        assert list(document["breakdown"]) == ["part", "chapter", "section"]
        assert document["command"].endswith(f"sign {_q(book)} --by 'A. Reviewer' --json")
        assert [name.rsplit("/", 1)[-1] for name in changed] == ["signoff.md", "spec.signed.md"]

    def test_write_prints_the_state_it_left_the_outline_in_and_writes_the_same_text(
        self, signed, capsys, written, monkeypatch
    ):
        def feed():
            monkeypatch.setattr(sys, "stdin", io.StringIO(SPEC_TWO_CHAPTERS))

        feed()
        record = _record(capsys, written, feed)
        document = assert_same_dict(
            "draft spec write", [str(signed)], capsys, between=record.between
        )
        _keys(document, "path", "digest", "state")
        assert document["command"] == f"python -m chitragupta.draft spec write {_q(signed)} --json"

    @pytest.mark.parametrize("dry_run", [["--dry-run"], []])
    def test_seed_reports_each_chapter_and_seeds_the_same_dossiers(
        self, signed, dry_run, capsys, written
    ):
        argv = [str(signed), "--genre", "textbook-chapter", *dry_run]
        record = _record(capsys, written)
        document = assert_same_dict("draft spec seed", argv, capsys, between=record.between)
        changed = record.changed()
        _keys(document, "dry_run", "chapters")
        assert document["command"].endswith(
            " --genre textbook-chapter " + " ".join([*dry_run, "--json"])
        )
        assert bool(changed) is not bool(dry_run)

    def test_unit_accept_prints_the_gate_and_records_the_same_acceptance(
        self, signed, capsys, written
    ):
        write_unit_draft(signed, "ch-model")
        argv = [str(signed), "ch-model", "--source", "smith_example_2024"]
        record = _record(capsys, written)
        document = assert_same_dict("draft unit accept", argv, capsys, between=record.between)
        changed = record.changed()
        _keys(document, "unit", "input_digest", "path", "gate")
        assert document["command"] == (
            f"python -m chitragupta.draft unit accept {_q(signed)} ch-model "
            "--source smith_example_2024 --json"
        )
        assert [name.rsplit("/", 1)[-1] for name in changed] == ["ch-model.json"]
        assert document["gate"]["ok"] is True

    def test_unit_accept_many_prints_each_unit_and_records_the_same_acceptances(
        self, signed, capsys, written
    ):
        write_unit_draft(signed, "ch-model")
        argv = [str(signed), "ch-model", "ch-missing"]
        record = _record(capsys, written)
        document = assert_same_dict("draft unit accept-many", argv, capsys, between=record.between)
        changed = record.changed()
        _keys(document, "units", "accepted")
        assert document["command"] == (
            f"python -m chitragupta.draft unit accept-many {_q(signed)} ch-model ch-missing --json"
        )
        assert [(row["unit"], row["accepted"]) for row in document["units"]] == [
            ("ch-model", True),
            ("ch-missing", False),
        ]
        assert [name.rsplit("/", 1)[-1] for name in changed] == ["ch-model.json"]

    def test_unit_accepts_gate_lines_go_to_stderr_under_json(self, signed, capsys):
        write_unit_draft(signed, "ch-model")
        argv = ["accept", str(signed), "ch-model"]
        assert unit_cli.main(argv) == 0
        text = capsys.readouterr()
        assert unit_cli.main([*argv, "--json"]) == 0
        captured = capsys.readouterr()
        gate = unit_cli.render_accept(json.loads(captured.out)).split("Accepted")[0]
        assert (captured.err, text.err) == (gate, "")

    @pytest.mark.parametrize(
        "cli, argv, verb, reason",
        [
            (spec_cli, ["init", "{b}"], "draft spec init", "conflict"),
            (spec_cli, ["init", "{t}/elsewhere"], "draft spec init", "outside_project"),
            (spec_cli, ["sign", "{t}/elsewhere"], "draft spec sign", "outside_project"),
            (spec_cli, ["seed", "{b}", "--genre", "survey"], "draft spec seed", "conflict"),
            (unit_cli, ["accept", "{b}", "ch-model"], "draft unit accept", "conflict"),
        ],
    )
    def test_each_refusal_is_one_document(
        self, book, example_ledger, tmp_path, capsys, written, cli, argv, verb, reason
    ):
        argv = [a.format(b=book, t=tmp_path) for a in argv]
        assert_refusal_twin(cli.main, argv, capsys, written(), verb, reason, 1)

    def test_a_gate_refusal_keeps_the_gate_report_before_its_sentence(
        self, signed, capsys, written
    ):
        write_unit_draft(signed, "ch-model", "Citing @not_in_the_ledger_2030.\n")
        argv = ["accept", str(signed), "ch-model"]
        _, text = assert_refusal_twin(
            unit_cli.main, argv, capsys, written(), "draft unit accept", "conflict", 1
        )
        assert "not_in_the_ledger_2030" in text.out


class TestStyleNotes:
    @pytest.fixture
    def stdin(self, monkeypatch):
        def feed(text="Short declarative sentences.\n"):
            monkeypatch.setattr(sys, "stdin", io.StringIO(text))

        feed()
        return feed

    def test_write_and_show_print_the_same_in_either_mode(self, ledger_con, stdin, capsys, written):
        add_item("sample_dt_sync_2023", "Original parsed text for the paper.")
        ledger_con.execute("UPDATE items SET pdf_hash = 'h' WHERE citekey = 'sample_dt_sync_2023'")
        ledger_con.commit()
        record = _record(capsys, written, stdin)
        document = assert_same_dict(
            "draft style-notes write", ["sample_dt_sync_2023"], capsys, between=record.between
        )
        assert list(document) == ["verb", "command", "version", "path", "notes"]
        assert record.changed() == [
            "content/overlap/docs/sample_dt_sync_2023.fpr",
            "content/style/citekeys/sample_dt_sync_2023.md",
        ]
        shown = assert_same_dict("draft style-notes show", ["sample_dt_sync_2023"], capsys)
        assert shown["state"] == "fresh"
        config.PARSED_DIR.joinpath("sample_dt_sync_2023.txt").write_text("Other.", encoding="utf-8")
        assert (
            assert_same_dict("draft style-notes show", ["sample_dt_sync_2023"], capsys)["state"]
            == "stale"
        )
        assert style_notes_cli.main(["show", "sample_dt_sync_2023"]) == 0
        assert "[STALE" in capsys.readouterr().out

    def test_show_of_nothing_says_so(self, ledger_con, capsys):
        shown = assert_same_dict("draft style-notes show", ["sample_dt_sync_2023"], capsys)
        assert shown["state"] == "missing"
        assert style_notes_cli.main(["show", "sample_dt_sync_2023"]) == 0
        assert capsys.readouterr().out == "no style note recorded for sample_dt_sync_2023\n"

    @pytest.mark.parametrize(
        "citekey, note", [("sample_dt_factory_2022", "A note.\n"), ("sample_dt_sync_2023", "  \n")]
    )
    def test_a_refused_note_is_one_document(
        self, ledger_con, stdin, citekey, note, capsys, written
    ):
        add_item("sample_dt_sync_2023", "Original parsed text.")
        stdin(note)
        record = written()
        text_code = style_notes_cli.main(["write", citekey])
        text = capsys.readouterr()
        record.between()
        stdin(note)
        assert style_notes_cli.main(["write", citekey, "--json"]) == text_code == 1
        captured = capsys.readouterr()
        assert json.loads(captured.out)["refusal"]["reason"] == "refused"
        assert captured.err == text.err and text.out == ""
        record.changed()


class TestTldr:
    @pytest.fixture
    def stdin(self, monkeypatch):
        def feed(text="A summary from stdin.\n"):
            monkeypatch.setattr(sys, "stdin", io.StringIO(text))

        feed()
        return feed

    def test_write_reads_its_summary_from_stdin_in_either_mode(
        self, ledger_con, stdin, capsys, written
    ):
        add_item("smith2024", "Original parsed text.")
        record = _record(capsys, written, stdin)
        document = assert_same_dict(
            "draft tldr write", ["smith2024"], capsys, between=record.between
        )
        changed = record.changed()
        assert list(document) == ["verb", "command", "version", "path", "notes"]
        assert document["command"] == "python -m chitragupta.draft tldr write smith2024 --json"
        assert changed == [f"content/{config.TLDR_DIR.name}/smith2024.json"]

    @pytest.mark.parametrize(
        "citekey, summary", [("bogus2099", "A summary.\n"), ("smith2024", "  \n")]
    )
    def test_a_refused_summary_is_one_document(
        self, ledger_con, stdin, citekey, summary, capsys, written
    ):
        add_item("smith2024", "Original parsed text.")
        stdin(summary)
        record = written()
        text_code = tldr_cli.main(["write", citekey])
        text = capsys.readouterr()
        record.between()
        stdin(summary)
        assert tldr_cli.main(["write", citekey, "--json"]) == text_code == 1
        captured = capsys.readouterr()
        document = json.loads(captured.out)
        assert document["refusal"]["reason"] == "refused"
        assert captured.err == text.err and text.out == ""
        record.changed()
