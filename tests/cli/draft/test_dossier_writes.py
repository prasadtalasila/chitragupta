import json
import shlex
import tarfile

import pytest

from chitragupta.cli.draft import _dossier_reads, _dossier_run, _dossier_writes
from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.cli.draft import retrieve as retrieve_cli
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import _versions
from chitragupta.core.refusals import NotFound
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._refusal import refusal_in
from tests.cli._same_dict import assert_same_dict
from tests.cli.draft.test_retrieve import merged
from tests.conftest import prune_fixture, seed_renames


@pytest.fixture
def draft(dossier_draft):
    return dossier_draft


def _payload(argv):
    args = dossier_cli.build_parser().parse_args(argv)
    return args.command, _dossier_writes.ARGS[args.command](args)


def _recording(monkeypatch, command):
    built = []
    build = _dossier_writes.ARGS[command]
    monkeypatch.setitem(_dossier_writes.ARGS, command, lambda a: built.append(build(a)) or built[0])
    return built


def _archived(draft, tmp_path):
    out = tmp_path / "b.tar.gz"
    dossier.init(draft, "survey")
    for n in range(11):
        (draft.parent / f"extra{n}.md").write_text(f"# {n}\n", encoding="utf-8")
    dossier.export([], out)
    return out


def _payloads(draft, tmp_path):
    archive = _archived(draft, tmp_path)
    found = [
        _payload(["list"]),
        _payload(["restore", str(archive)]),
        _payload(["restore", str(archive), "--force"]),
        _payload(["export", "--out", str(tmp_path / "c.tar.gz")]),
        _payload(["mark-revision", str(draft), "--label", "a 'pass'"]),
        _payload(["mark-revision", str(draft)]),
        _payload(["stamp", str(draft)]),
        _payload(["set-language", str(draft), "en-GB"]),
    ]
    prune_fixture(draft)
    found += [
        _payload(["prune", str(draft)]),
        _payload(["prune", str(draft), "--apply"]),
        _payload(["prune", str(draft)]),
    ]
    return found


class TestRendersFromItsPayload:
    def test_each_write_renders_from_its_payload_alone(self, draft, tmp_path, monkeypatch):
        for index, (command, payload) in enumerate(_payloads(draft, tmp_path)):
            sealed = tmp_path / f"sealed-{index}"
            sealed.mkdir()
            assert_renders_from_its_payload(
                _dossier_writes.RENDERS[command], payload, sealed, monkeypatch
            )

    @pytest.mark.parametrize("outline", [[], ["--outline"]])
    def test_init_renders_from_its_payload(self, draft, outline, tmp_path, monkeypatch):
        for command, payload in (
            _payload(["init", str(draft), "--genre", "survey", *outline]),
            _payload(["init", str(draft), "--genre", "survey"]),
        ):
            sealed = tmp_path / f"sealed-{len(payload['created'])}"
            sealed.mkdir()
            assert_renders_from_its_payload(
                _dossier_writes.RENDERS[command], payload, sealed, monkeypatch
            )

    @pytest.mark.parametrize("same", [True, False])
    def test_apply_renames_renders_from_its_payload(
        self, renames_draft, same, tmp_path, monkeypatch
    ):
        renames_draft.write_text("[@old_2023] and [@other_2020].\n", encoding="utf-8")
        seed_renames(
            ["fine_2020"], [("old_2023", "gone_2023", True), ("other_2020", "fine_2020", same)]
        )
        command, payload = _payload(["apply-renames", str(renames_draft)])
        assert payload["refused"] and payload["applied"]
        assert_renders_from_its_payload(
            _dossier_writes.RENDERS[command], payload, tmp_path, monkeypatch
        )

    def test_nothing_to_rename_renders_from_its_payload(self, renames_draft, tmp_path, monkeypatch):
        seed_renames([], [])
        command, payload = _payload(["apply-renames", str(renames_draft)])
        assert_renders_from_its_payload(
            _dossier_writes.RENDERS[command], payload, tmp_path, monkeypatch
        )


class TestStdoutIsWhatThePayloadRenders:
    @pytest.mark.parametrize(
        "argv",
        [
            ["init", "{d}", "--genre", "survey"],
            ["mark-revision", "{d}", "--label", "x"],
            ["stamp", "{d}"],
            ["prune", "{d}"],
            ["set-language", "{d}", "en-IN"],
            ["list"],
        ],
        ids=" ".join,
    )
    def test_main_writes_the_rendered_payload(self, draft, argv, capsys, monkeypatch):
        dossier.init(draft, "survey")
        argv = [a.format(d=draft) for a in argv]
        built = _recording(monkeypatch, argv[0])
        capsys.readouterr()
        assert dossier_cli.main(argv) == 0
        assert capsys.readouterr().out == _dossier_writes.RENDERS[argv[0]](built[0])

    def test_export_and_restore_write_the_rendered_payload(
        self, draft, tmp_path, capsys, monkeypatch
    ):
        archive = _archived(draft, tmp_path)
        for argv in (["export", "--out", str(tmp_path / "c.tar.gz")], ["restore", str(archive)]):
            built = _recording(monkeypatch, argv[0])
            capsys.readouterr()
            assert dossier_cli.main(argv) == 0
            assert capsys.readouterr().out == _dossier_writes.RENDERS[argv[0]](built[0])

    def test_apply_renames_json_is_the_payload_less_the_draft(self, renames_draft, capsys):
        seed_renames(["new_2023"], [("old_2023", "new_2023", True)])
        assert dossier_cli.main(["apply-renames", str(renames_draft), "--json"]) == 0
        document = json.loads(capsys.readouterr().out)
        assert list(document) == [
            "verb",
            "command",
            "version",
            "applied",
            "refused",
            "dropped",
            "said",
            "notes",
        ]
        assert list(document["applied"][0]) == ["old", "new", "same_pdf", "files"]


class TestTheExitCode:
    def test_apply_renames_json_exits_1_when_a_rename_was_refused(self, renames_draft, capsys):
        seed_renames([], [("old_2023", "new_2023", True)])
        assert dossier_cli.main(["apply-renames", str(renames_draft), "--json"]) == 1
        assert json.loads(capsys.readouterr().out)["applied"] == []

    def test_prune_exits_1_only_for_a_refused_named_key(self, draft):
        prune_fixture(draft)
        assert dossier_cli.main(["prune", str(draft), "--citekey", "kept_2024"]) == 1
        assert dossier_cli.main(["prune", str(draft), "--citekey", "cut_2023"]) == 0


class TestMergedStreams:
    def test_mark_revision_warns_before_it_reports_the_marker(self, draft, monkeypatch):
        dossier.init(draft, "survey")
        snap = _versions.take(draft, trigger="mark-revision")
        (snap.path / _versions.SNAPSHOT_JSON).write_text("{not json", encoding="utf-8")
        stream = merged(monkeypatch)
        assert dossier_cli.main(["mark-revision", str(draft)]) == 0
        lines = stream.getvalue().splitlines()
        assert lines[0].startswith("[warning] ") and lines[0].endswith("; no snapshot taken")
        assert lines[1].startswith("Marked a revision boundary in ")

    def test_apply_renames_refusals_come_between_nothing_and_the_swaps(
        self, renames_draft, monkeypatch
    ):
        renames_draft.write_text("[@old_2023] and [@other_2020].\n", encoding="utf-8")
        seed_renames(
            ["fine_2020"], [("old_2023", "gone_2023", True), ("other_2020", "fine_2020", False)]
        )
        stream = merged(monkeypatch)
        assert dossier_cli.main(["apply-renames", str(renames_draft)]) == 1
        lines = stream.getvalue().splitlines()
        assert lines[0].startswith("[refused] old_2023 was renamed to gone_2023")
        assert lines[1] == "renamed other_2020 -> fine_2020 in 1 file(s)"
        assert lines[2].endswith(f"chitragupta review quotation {renames_draft}")


class TestRefusals:
    @pytest.mark.parametrize(
        "argv, stream, first",
        [
            (["init", "{s}", "--genre", "survey"], "err", "[error] "),
            (["mark-revision", "{s}"], "err", "[error] "),
            (["apply-renames", "nowhere.md"], "err", "[error] no draft at nowhere.md"),
            (["stamp", "nowhere.md"], "out", "No such draft: nowhere.md"),
            (["stamp", "{d}"], "out", "No dossier at "),
            (["stamp", "{s}"], "err", "[error] "),
            (["prune", "nowhere.md"], "out", "No such draft: nowhere.md"),
            (["prune", "{s}"], "err", "[error] "),
            (["set-language", "{d}", "en-GB"], "err", "  No scope.md for "),
            (["set-language", "{d}", "nonsense!"], "err", "  'nonsense!' is not a BCP-47"),
            (["set-language", "{s}", "en-GB"], "err", "[error] "),
            (
                ["export", "nothing", "--out", "{t}"],
                "err",
                "[error] Nothing to export matching nothing.",
            ),
            (["restore", "nope.tar.gz"], "err", "No such archive: nope.tar.gz"),
            (["restore", "{d}"], "err", "[error] "),
        ],
    )
    def test_each_refusal_keeps_its_stream_and_code(
        self, draft, tmp_path, capsys, argv, stream, first
    ):
        stray = tmp_path / "stray.md"
        stray.write_text("# x\n", encoding="utf-8")
        names = {"d": draft, "s": stray, "t": tmp_path / "b.tar.gz"}
        assert dossier_cli.main([a.format(**names) for a in argv]) == 1
        captured = capsys.readouterr()
        shown = captured.out if stream == "out" else captured.err
        assert shown.startswith(first)
        assert (captured.err if stream == "out" else captured.out) == ""

    def test_a_refusal_the_command_does_not_raise_escapes(self, draft, monkeypatch):
        def refused(_args):
            raise NotFound("not init's")

        monkeypatch.setitem(_dossier_writes.ARGS, "init", refused)
        with pytest.raises(NotFound):
            dossier_cli.main(["init", str(draft), "--genre", "survey"])

    def test_list_catches_nothing(self, isolated_config, monkeypatch):
        def refused(_args):
            raise dossier.DossierError("not list's")

        monkeypatch.setitem(_dossier_writes.ARGS, "list", refused)
        with pytest.raises(dossier.DossierError):
            dossier_cli.main(["list"])


def test_every_split_write_builds_and_renders():
    tables = (_dossier_writes.BUILDS, _dossier_writes.RENDERS, _dossier_writes.ARGS)
    assert all(set(table) == set(_dossier_writes.LINES) for table in tables)
    assert set(_dossier_writes.REFUSALS) == set(_dossier_writes.LINES)


def test_every_subcommand_runs_through_one_table():
    commands = set(_dossier_reads.BUILDS) | set(_dossier_writes.BUILDS) | {"pick"}
    commands |= {"rename-heading", "drop-pick"}
    assert set(_dossier_run.BUILDS) == set(_dossier_run.RENDERS) == commands
    assert dossier_cli.BUILDS is _dossier_run.BUILDS
    assert set(_dossier_reads.BUILDS).isdisjoint(_dossier_writes.BUILDS)


class TestExportJson:
    def test_the_text_is_rendered_from_the_printed_document(self, draft, tmp_path, capsys):
        dossier.init(draft, "survey")
        out = tmp_path / "b.tar.gz"
        argv = [draft.parent.name, "--out", str(out), "--with-rendered"]
        document = assert_same_dict("draft dossier export", argv, capsys)
        assert document["command"] == shlex.join(
            ["python", "-m", "chitragupta.draft", "dossier", "export", *argv, "--json"]
        )
        assert (document["archive"], document["notes"]) == (str(out), [])
        with tarfile.open(out) as archive:
            assert len(archive.getnames()) == document["count"]

    def test_a_refusal_is_one_document_and_its_line_on_stderr(self, draft, tmp_path, capsys):
        argv = ["export", "nothing", "--out", str(tmp_path / "b.tar.gz")]
        assert dossier_cli.main(argv) == 1
        text = capsys.readouterr()
        assert dossier_cli.main([*argv, "--json"]) == 1
        captured = capsys.readouterr()
        refusal_in(captured.out, "draft dossier export", "refused", 1)
        assert captured.err == text.err == "[error] Nothing to export matching nothing.\n"
        assert not (tmp_path / "b.tar.gz").exists()


@pytest.mark.parametrize("as_json", [False, True])
def test_style_from_an_unknown_collection_is_refused(draft, capsys, as_json):
    ledger.connect().close()
    dossier.init(draft, "survey")
    argv = ["style", str(draft), "--from", 'collection "nope"', *(["--json"] if as_json else [])]

    assert dossier_cli.main(argv) == 2

    out, err = capsys.readouterr()
    assert err.startswith("[error] ")
    assert "no collection 'nope'" in err
    if as_json:
        refusal_in(out, "draft dossier style", "usage", 2)
    else:
        assert out == ""


def test_style_from_given_twice_names_every_bad_choice(draft, capsys):
    ledger.connect().close()
    dossier.init(draft, "survey")
    argv = ["style", str(draft), "--from", 'collection "nope"', "--from", "sample_missing_2020"]
    assert dossier_cli.main(argv) == 2
    err = capsys.readouterr().err
    assert "no collection 'nope'" in err
    assert "sample_missing_2020 is not in the ledger" in err


def test_init_style_from_given_twice_names_every_bad_choice(draft, capsys):
    ledger.connect().close()
    argv = ["init", str(draft), "--genre", "survey", "--style-from", "sample_missing_2020"]
    assert dossier_cli.main([*argv, "--style-from", "sample_missing_2021"]) == 1
    assert (
        "sample_missing_2020, sample_missing_2021 are not in the ledger" in capsys.readouterr().err
    )
    assert not dossier.dossier_dir(draft).exists()


def test_the_retrieval_template_names_every_origin_the_flag_takes(draft):
    dossier.init(draft, "survey")
    written = (dossier.dossier_dir(draft) / "retrieval.md").read_text(encoding="utf-8")
    (search,) = (
        action.choices["search"]
        for action in retrieve_cli.build_parser()._actions
        if isinstance(action.choices, dict)
    )
    (origins,) = (a.choices for a in search._actions if "--origin" in a.option_strings)
    assert [name for name in origins if f"`{name}`" not in written] == []
