import dataclasses
import json
import shlex

import pytest

from chitragupta.cli.draft import registry as registry_cli
from chitragupta.cli.draft import spec as spec_cli
from chitragupta.cli.draft import unit as unit_cli
from chitragupta.core import events
from chitragupta.core.draft import dossier, spec
from chitragupta.core.draft.registry import _commands
from chitragupta.core.refusals import NotFound
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._refusal import refusal_in
from tests.cli._same_dict import assert_same_dict
from tests.cli.draft.test_retrieve import merged
from tests.kits.book import (
    accept_unit,
    edit_one_chapter,
    REGISTRY_SPEC,
    SPEC_TWO_CHAPTERS,
    write_spec,
)

BOOK_SPEC = REGISTRY_SPEC

CLIS = {"spec": spec_cli, "unit": unit_cli, "registry": registry_cli}

BASELINE = {
    "glossary": "- **Baseline** -- a value.",
    "math": {"M_0": "M_0"},
    "symbols": [("M_0", "**Baseline**")],
}


@pytest.fixture
def book(signed_book, monkeypatch):
    monkeypatch.setattr(_commands, "markdown_to_latex", lambda texts: list(texts))
    accept_unit(signed_book, "ch-model", "See [the data half](#ch-data).\n", **BASELINE)
    return signed_book


def _argv(argv, book, tmp_path):
    return [a.format(b=book, t=tmp_path) for a in argv]


def capture(verb, argv, monkeypatch):
    cli = CLIS[verb]
    args = cli.build_parser().parse_args(argv)
    mode, seen = cli.MODES[args.command], []

    def build(parsed):
        seen.append(mode.build(parsed))
        return seen[-1]

    monkeypatch.setitem(cli.MODES, args.command, dataclasses.replace(mode, build=build))
    return args.command, cli.main(argv), seen


CASES = [
    ("spec", ["show", "{b}"]),
    ("spec", ["show", "{b}", "--unit", "sec-model-what"]),
    ("spec", ["sign", "{b}", "--by", "A. Reviewer"]),
    ("spec", ["status", "{b}"]),
    ("spec", ["status", "{b}", "--pipeline"]),
    ("spec", ["status", "--all"]),
    ("spec", ["align", "{b}"]),
    ("spec", ["seed", "{b}", "--genre", "textbook-chapter", "--dry-run"]),
    ("spec", ["seed", "{b}", "--genre", "textbook-chapter"]),
    ("unit", ["contract", "{b}", "ch-data", "--source", "smith_example_2024"]),
    ("unit", ["accept", "{b}", "ch-model"]),
    ("unit", ["status", "{b}"]),
    ("registry", ["build", "{b}", "--glossary", "{t}/g.tex", "--notation", "{t}/n.tex"]),
    ("registry", ["build", "{b}", "--index", "{t}/index-terms.json"]),
    ("registry", ["check", "{b}"]),
    ("registry", ["excerpt", "{b}", "ch-data"]),
]


def _ids(case):
    return " ".join([case[0], *case[1][:2], *case[1][2:3]])


class TestStdoutIsWhatThePayloadRenders:
    @pytest.mark.parametrize("case", CASES, ids=[_ids(c) for c in CASES])
    def test_main_writes_the_rendered_payload(self, book, tmp_path, case, monkeypatch, capsys):
        verb, argv = case
        capsys.readouterr()
        command, _, (payload,) = capture(verb, _argv(argv, book, tmp_path), monkeypatch)
        assert capsys.readouterr().out == CLIS[verb].RENDERS[command](payload)

    @pytest.mark.parametrize("case", CASES, ids=[_ids(c) for c in CASES])
    def test_render_text_reads_the_payload_alone(self, book, tmp_path, case, monkeypatch):
        verb, argv = case
        command, _, (payload,) = capture(verb, _argv(argv, book, tmp_path), monkeypatch)
        render = CLIS[verb].RENDERS[command]
        assert_renders_from_its_payload(render, payload, tmp_path, monkeypatch)

    def test_init_writes_the_rendered_payload(self, isolated_config, tmp_path, monkeypatch, capsys):
        fresh = isolated_config.DRAFTS_DIR / "fresh"
        _, code, (payload,) = capture("spec", ["init", str(fresh)], monkeypatch)
        assert code == 0
        assert capsys.readouterr().out == spec_cli.RENDERS["init"](payload)
        assert_renders_from_its_payload(spec_cli.RENDERS["init"], payload, tmp_path, monkeypatch)

    def test_a_first_sign_off_renders_the_stamped_year(
        self, isolated_config, tmp_path, monkeypatch, capsys
    ):
        fresh = isolated_config.DRAFTS_DIR / "fresh"
        spec_cli.main(["init", str(fresh), "--author", "A. Author"])
        capsys.readouterr()
        _, code, (payload,) = capture("spec", ["sign", str(fresh)], monkeypatch)
        assert code == 0 and payload["stamped"]
        assert capsys.readouterr().out == spec_cli.RENDERS["sign"](payload)
        assert_renders_from_its_payload(spec_cli.RENDERS["sign"], payload, tmp_path, monkeypatch)

    @pytest.mark.parametrize("edit", ["chapter", "outside", "gone", "unchanged", "older"])
    def test_every_status_renders_from_its_payload(
        self, book_dir, tmp_path, monkeypatch, capsys, edit
    ):
        write_spec(book_dir, SPEC_TWO_CHAPTERS)
        spec_cli.main(["sign", str(book_dir)])
        edited = {
            "chapter": edit_one_chapter(SPEC_TWO_CHAPTERS),
            "outside": SPEC_TWO_CHAPTERS.replace("# Composable", "# Composed"),
            "gone": SPEC_TWO_CHAPTERS.split("### Chapter 2")[0],
            "unchanged": SPEC_TWO_CHAPTERS,
            "older": edit_one_chapter(SPEC_TWO_CHAPTERS),
        }[edit]
        if edit == "older":
            spec.signoff_path(book_dir).write_text(
                f"- spec digest: `{spec.digest(SPEC_TWO_CHAPTERS)}`\n", encoding="utf-8"
            )
        write_spec(book_dir, edited)
        capsys.readouterr()
        _, code, (payload,) = capture("spec", ["status", str(book_dir)], monkeypatch)
        assert code == (0 if edit == "unchanged" else 1)
        assert capsys.readouterr().out == spec_cli.RENDERS["status"](payload)
        assert_renders_from_its_payload(spec_cli.RENDERS["status"], payload, tmp_path, monkeypatch)

    def test_a_refused_index_table_renders_no_index_line(self, book, tmp_path, monkeypatch):
        (spec.spec_dir(book) / "index.toml").write_text(
            '[variants]\nghost = ["x"]\n', encoding="utf-8"
        )
        argv = ["build", str(book), "--index", str(tmp_path / "t.json")]
        _, code, (payload,) = capture("registry", argv, monkeypatch)
        assert code == 1 and payload["index"]["problems"]
        assert (
            registry_cli.RENDERS["build"](payload)
            == "".join(f"Wrote {path}.\n" for path in payload["written"])
            + "  1 of 2 unit(s) accepted and read. Not read, because not accepted: ch-data.\n"
        )


class TestJson:
    def test_the_read_views_are_rendered_from_their_printed_documents(self, book, capsys):
        capsys.readouterr()
        shown = [
            assert_same_dict("draft spec show", [str(book)], capsys),
            assert_same_dict("draft spec show", [str(book), "--unit", "ch-model"], capsys),
            assert_same_dict("draft spec status", [str(book)], capsys),
            assert_same_dict("draft registry check", [str(book)], capsys),
            assert_same_dict("draft registry excerpt", [str(book), "ch-model"], capsys),
        ]
        quoted = shlex.quote(str(book))
        assert [document["command"] for document in shown] == [
            f"python -m chitragupta.draft spec show {quoted} --json",
            f"python -m chitragupta.draft spec show {quoted} --unit ch-model --json",
            f"python -m chitragupta.draft spec status {quoted} --json",
            f"python -m chitragupta.draft registry check {quoted} --json",
            f"python -m chitragupta.draft registry excerpt {quoted} ch-model --json",
        ]
        assert [document["view"] for document in shown[:2]] == ["tree", "unit"]
        assert shown[1]["unit"]["id"] == "ch-model"
        assert shown[3]["accepted"] == ["ch-model"] and shown[4]["notes"] == []

    @pytest.mark.parametrize(
        "verb, argv, reason",
        [
            ("draft spec show", ["show", "{b}", "--unit", "ch-nope"], "not_found"),
            ("draft spec status", ["status", "{n}"], "outside_project"),
            ("draft registry check", ["check", "{n}"], "conflict"),
            ("draft registry excerpt", ["excerpt", "{n}", "ch-model"], "conflict"),
        ],
    )
    def test_a_read_views_refusal_is_one_document(self, book, verb, argv, reason, capsys):
        argv = [a.format(b=book, n=book.parent / "no-book") for a in argv]
        cli = CLIS[verb.split()[1]]
        text_code = cli.main(argv)
        text = capsys.readouterr()
        assert cli.main([*argv, "--json"]) == text_code == 1
        captured = capsys.readouterr()
        refusal_in(captured.out, verb, reason, 1)
        assert (text.out, captured.err) == ("", text.err)

    def test_the_text_is_rendered_from_the_printed_document(self, book, capsys):
        capsys.readouterr()
        align = assert_same_dict("draft spec align", [str(book)], capsys)
        contract = assert_same_dict("draft unit contract", [str(book), "ch-model"], capsys)
        status = assert_same_dict("draft unit status", [str(book)], capsys)
        assert [document["verb"] for document in (align, contract, status)] == [
            "draft spec align",
            "draft unit contract",
            "draft unit status",
        ]

    def test_align_prints_the_whole_payload_sorted(self, book, monkeypatch, capsys):
        capsys.readouterr()
        _, code, (payload,) = capture("spec", ["align", str(book), "--json"], monkeypatch)
        assert capsys.readouterr().out == json.dumps(payload, indent=2, sort_keys=True) + "\n"
        assert (payload["spec"], payload["verb"]) == (str(spec.spec_path(book)), "draft spec align")
        assert code == (1 if payload["findings"] else 0)

    @pytest.mark.parametrize(
        "argv", [["contract", "{b}", "ch-model", "--json"], ["status", "{b}", "--json"]]
    )
    def test_unit_prints_the_whole_payload_sorted(self, book, tmp_path, argv, monkeypatch, capsys):
        capsys.readouterr()
        _, _, (payload,) = capture("unit", _argv(argv, book, tmp_path), monkeypatch)
        assert capsys.readouterr().out == json.dumps(payload, indent=2, sort_keys=True) + "\n"


class TestMergedStreams:
    def test_index_problems_print_between_the_registries_and_the_page(
        self, book, tmp_path, monkeypatch
    ):
        (spec.spec_dir(book) / "index.toml").write_text(
            '[variants]\nghost = ["x"]\n', encoding="utf-8"
        )
        stream = merged(monkeypatch)
        argv = ["build", str(book), "--index", str(tmp_path / "t.json")]
        assert registry_cli.main([*argv, "--glossary", str(tmp_path / "g.tex")]) == 1
        text = stream.getvalue()
        assert (
            text.index("accepted and read.")
            < text.index("  [index] ")
            < text.index("problem(s) in index.toml; no t.json written.")
            < text.index(f"Wrote {tmp_path / 'g.tex'}.")
        )

    def test_the_gates_lines_print_before_the_acceptance_refusal(self, book, monkeypatch):
        (book / "ch-data.md").write_text(
            "# ch-data\n\n## The link\n\n## Its failure modes\n\nCiting @not_in_the_ledger_2030.\n",
            encoding="utf-8",
        )
        stream = merged(monkeypatch)
        assert unit_cli.main(["accept", str(book), "ch-data"]) == 1
        text = stream.getvalue()
        assert text.index("not_in_the_ledger_2030") < text.index("[error] the citation gate")

    def test_the_spec_line_prints_before_the_scaffold_lines(self, isolated_config, monkeypatch):
        stream = merged(monkeypatch)
        assert spec_cli.main(["init", str(isolated_config.DRAFTS_DIR / "fresh")]) == 0
        lines = stream.getvalue().splitlines()
        assert lines[0].startswith("Wrote ") and "spec sign" in lines[0]
        assert [line.rsplit(": ", 1)[1] for line in lines[1:]] == [
            "the preface is yours to write.",
            "the copyright page is yours to edit.",
            "the index's exceptions are yours to edit.",
        ]


class TestRefusals:
    def test_a_refusal_outside_a_modes_table_escapes(self, book, monkeypatch):
        def refused(parsed):
            raise NotFound("not mine to print")

        mode = registry_cli.MODES["check"]
        monkeypatch.setitem(registry_cli.MODES, "check", dataclasses.replace(mode, build=refused))
        with pytest.raises(NotFound):
            registry_cli.main(["check", str(book)])

    @pytest.mark.parametrize(
        "verb, argv, line",
        [
            ("spec", ["show", "{b}", "--unit", "nope"], "[error] no unit `nope` in "),
            ("spec", ["init", "{b}"], "[error] "),
            ("unit", ["contract", "{b}", "nope"], "[error] `nope` is not a unit of "),
            ("registry", ["excerpt", "{t}/elsewhere", "ch-data"], "[error] "),
        ],
    )
    def test_a_modes_own_refusal_is_one_line_on_stderr(
        self, book, tmp_path, verb, argv, line, capsys
    ):
        capsys.readouterr()
        assert CLIS[verb].main(_argv(argv, book, tmp_path)) == 1
        out, err = capsys.readouterr()
        assert out == "" and err.startswith(line) and err.count("\n") == 1

    def test_a_note_from_the_build_reaches_the_dispatchers_renderer(
        self, book, monkeypatch, capsys
    ):
        def noted(parsed):
            events.emit({"kind": "notice", "channel": "note", "text": "a note"})
            return mode.build(parsed)

        mode = registry_cli.MODES["check"]
        monkeypatch.setitem(registry_cli.MODES, "check", dataclasses.replace(mode, build=noted))
        capsys.readouterr()
        assert registry_cli.main(["check", str(book)]) == 0
        assert capsys.readouterr().err == "a note\n"


class TestSpecStatusViews:
    def test_the_pipeline_prints_a_line_per_stop(self, book, capsys):
        assert spec_cli.main(["status", str(book), "--pipeline"]) == 0
        assert capsys.readouterr().out.splitlines() == [
            f"{dossier.draft_relpath(book)}: Composable Digital Twins",
            "[x] Spec, done",
            f"[x] Sign-off 1, done -- Signed at digest {spec.recorded_digest(book)}.",
            "    Next: the outline is signed.",
            "[>] Chapters, current -- 1 / 2",
            "    Next: 1 chapter waits for you. Start with 2 The data half, not written yet.",
            "[ ] Assemble, blocked -- Waits for a signed outline and every unit accepted.",
            "    Next: accept every chapter before assembling; 2 The data half is not written yet.",
            "[~] Sign-off 2, unrecorded -- Not recorded: reading the assembled book is your "
            "own judgement, and no command records it.",
            "    Next: assemble the book; there is nothing to read yet.",
        ]

    def test_a_next_lines_reasons_follow_it(self, book, capsys):
        path = spec.spec_path(book)
        text = path.read_text("utf-8")
        path.write_text(text[: text.index("### The data half")], encoding="utf-8")
        spec_cli.main(["status", str(book), "--pipeline"])
        out = capsys.readouterr().out.splitlines()
        at = out.index("    Next: sign the outline again; a chapter was removed.")
        assert out[at + 1] == "        No longer in the outline: ch-data"

    def test_a_pipeline_that_does_not_parse_marks_its_spec(self, book, capsys):
        spec.spec_path(book).write_text("# Book\n\n## Part I\n", encoding="utf-8")
        spec_cli.main(["status", str(book), "--pipeline"])
        out = capsys.readouterr().out.splitlines()
        assert out[0] == f"{dossier.draft_relpath(book)}: an outline that does not parse"
        assert out[1].startswith("[>] Spec, problems -- [spec] ")

    def test_all_lists_every_book(self, book, capsys):
        assert spec_cli.main(["status", "--all"]) == 0
        assert capsys.readouterr().out == (
            f"{dossier.draft_relpath(book)}: Composable Digital Twins (signed)\n"
        )

    def test_all_with_no_book_says_so(self, isolated_config, capsys):
        assert spec_cli.main(["status", "--all"]) == 0
        assert capsys.readouterr().out == "No book has a spec yet.\n"

    @pytest.mark.parametrize(
        "argv, message",
        [
            (["status"], "Give a book path, or --all for every book."),
            (["status", "x", "--all"], "Give a book path or --all, not both."),
            (["status", "--all", "--pipeline"], "--pipeline reads one book, not --all."),
        ],
    )
    def test_neither_or_both_is_refused(self, isolated_config, argv, message, capsys):
        assert spec_cli.main(argv) == 2
        assert capsys.readouterr().err == f"[error] {message}\n"

    def test_the_pipeline_json_is_its_payload(self, book, capsys):
        assert spec_cli.main(["status", str(book), "--pipeline", "--json"]) == 0
        document = json.loads(capsys.readouterr().out)
        assert document["view"] == "pipeline"
        assert spec_cli.main(["status", str(book), "--json"]) == 0
        assert document["spec"] == json.loads(capsys.readouterr().out)
        assert unit_cli.main(["status", str(book), "--json"]) == 1
        assert document["units"] == json.loads(capsys.readouterr().out)
