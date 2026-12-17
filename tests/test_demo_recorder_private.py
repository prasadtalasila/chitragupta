import importlib.util
import json
import subprocess
from pathlib import Path

SCRIPTS = (
    Path(__file__).resolve().parent.parent / ".claude" / "skills" / "demo-recorder" / "scripts"
)


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


trim_cast = load("trim_cast")
trim_frames = load("trim_frames")
discover = load("discover")

EVENTS = [
    [0.5, "o", "intro"],
    [1.0, "o", "\r\n# 1. one\r\n"],
    [2.0, "o", "fine"],
    [3.0, "o", "\r\n# 2. two\r\n"],
    [4.0, "o", "broken"],
    [6.0, "o", "\r\n# 3. three\r\n"],
    [7.0, "o", "fine again"],
]


def step(marker, ok):
    return {"marker": marker, "ok": ok}


class TestTrimCast:
    def test_a_failed_step_is_cut_and_later_events_move_back(self):
        steps = [step("# 1.", True), step("# 2.", False), step("# 3.", True)]
        out = trim_cast.trim(EVENTS, steps)
        assert [e[2] for e in out] == [
            "intro",
            "\r\n# 1. one\r\n",
            "fine",
            "\r\n# 3. three\r\n",
            "fine again",
        ]
        assert [e[0] for e in out] == [0.5, 1.0, 2.0, 3.0, 4.0]

    def test_a_failed_last_step_runs_to_the_end_of_the_cast(self):
        out = trim_cast.trim(EVENTS, [step("# 1.", True), step("# 3.", False)])
        assert out[-1][2] == "broken"
        assert len(out) == 5

    def test_a_step_whose_marker_is_missing_is_left_alone(self):
        assert trim_cast.trim(EVENTS, [step("# 9.", False)]) == EVENTS

    def test_a_failed_step_after_which_no_marker_follows_ends_at_the_cast(self):
        out = trim_cast.trim(EVENTS, [step("# 2.", False), step("# 8.", True)])
        assert [e[2] for e in out][-1] == "fine"
        assert len(out) == 3

    def test_files_round_trip(self, tmp_path):
        source, target, report = tmp_path / "a.cast", tmp_path / "b.cast", tmp_path / "r.json"
        source.write_text(
            json.dumps({"version": 2}) + "\n" + "\n".join(json.dumps(e) for e in EVENTS) + "\n"
        )
        report.write_text(json.dumps({"steps": [step("# 2.", False), step("# 3.", True)]}))
        assert trim_cast.main([str(source), str(target), str(report)]) == 0
        lines = target.read_text().splitlines()
        assert json.loads(lines[0]) == {"version": 2}
        assert len(lines) == 1 + 5


FRAMES = [{"file": f"{n}.jpg", "at": float(n), "speed": 1} for n in range(6)]


class TestTrimFrames:
    def test_a_failed_step_drops_its_frames(self):
        steps = [{"ok": True, "first": 0, "last": 2}, {"ok": False, "first": 2, "last": 4}]
        assert trim_frames.kept(FRAMES, steps) == [0, 1, 4, 5]

    def test_each_frame_lasts_until_the_next_kept_one_and_a_cut_holds_one_second(self):
        out = trim_frames.lines(FRAMES, [0, 1, 4, 5])
        assert out[0] == "file '0.jpg'\nduration 1.000"
        assert out[1] == "file '1.jpg'\nduration 1.000"
        assert out[2] == "file '4.jpg'\nduration 1.000"
        assert out[3] == "file '5.jpg'\nduration 2.000"
        assert out[-1] == "file '5.jpg'"

    def test_speed_shortens_a_frame(self):
        frames = [{"file": "a", "at": 0.0, "speed": 4}, {"file": "b", "at": 4.0, "speed": 1}]
        assert trim_frames.lines(frames, [0, 1])[0] == "file 'a'\nduration 1.000"

    def test_nothing_kept_writes_no_frames(self):
        assert trim_frames.lines(FRAMES, []) == []

    def test_files_round_trip(self, tmp_path):
        frames, report, target = tmp_path / "f.json", tmp_path / "r.json", tmp_path / "frames.txt"
        frames.write_text(json.dumps(FRAMES))
        report.write_text(json.dumps({"steps": [{"ok": False, "first": 0, "last": 6}]}))
        assert trim_frames.main([str(frames), str(report), str(target)]) == 0
        assert target.read_text() == "\n"


def make_project(root):
    for name in ("drafts/survey", "dossiers/survey/s", "specs/books/b", "drafts/books/b/figures"):
        (root / "content" / name).mkdir(parents=True)
    (root / "papers").mkdir()
    (root / "papers" / "bibliography.bib").write_text("")
    (root / "config.toml").write_text("")
    (root / "content" / "ledger.sqlite").write_text("")
    (root / "content" / "drafts" / "survey" / "s.md").write_text("# S\n\n## One\n\n## Two\n")
    (root / "content" / "drafts" / "survey" / "README.md").write_text("x")
    (root / "content" / "drafts" / "books" / "b" / "ch.md").write_text("# C\n\n## Intro\n")
    (root / "content" / "drafts" / "books" / "b" / "figures" / "f.md").write_text("x")
    (root / "content" / "dossiers" / "survey" / "s" / "scope.md").write_text("- genre: survey\n")
    (root / "content" / "specs" / "books" / "b" / "spec.md").write_text("# B\n")
    (root / "content" / "specs" / "orphan").mkdir()
    (root / "content" / "specs" / "orphan" / "spec.md").write_text("# O\n")


class TestDiscover:
    def test_run_gives_the_exit_code_and_both_streams(self, tmp_path, monkeypatch):
        seen = {}

        def fake(argv, **kwargs):
            seen.update(argv=argv, env=kwargs["env"], cwd=kwargs["cwd"])
            return subprocess.CompletedProcess(argv, 3, "out", "err")

        monkeypatch.setattr(subprocess, "run", fake)
        assert discover.run(tmp_path, "py", "/repo", "m", "a") == (3, "outerr")
        assert seen["argv"] == ["py", "-m", "m", "a"]
        assert seen["env"]["PYTHONPATH"] == "/repo"
        assert seen["env"]["CHITRAGUPTA_PROJECT"] == str(tmp_path)

    def test_drafts_skip_figures_and_readmes(self, tmp_path):
        make_project(tmp_path)
        assert discover.drafts(tmp_path) == [
            "content/drafts/books/b/ch.md",
            "content/drafts/survey/s.md",
        ]

    def test_a_dossier_and_a_genre_are_found_from_the_draft_path(self, tmp_path):
        make_project(tmp_path)
        assert discover.dossier_of("content/drafts/survey/s.md") == "content/dossiers/survey/s"
        assert discover.genre(tmp_path, "content/drafts/survey/s.md") == "survey"
        assert discover.genre(tmp_path, "content/drafts/books/b/ch.md") is None
        scope = tmp_path / "content" / "dossiers" / "survey" / "s" / "scope.md"
        scope.write_text("- title: x\n")
        assert discover.genre(tmp_path, "content/drafts/survey/s.md") is None

    def test_books_are_the_specs_with_a_draft_folder(self, tmp_path):
        make_project(tmp_path)
        assert discover.books(tmp_path) == ["content/drafts/books/b"]

    def test_headings_are_the_first_h2_titles(self, tmp_path):
        make_project(tmp_path)
        assert discover.headings(tmp_path, "content/drafts/survey/s.md", 1) == ["One"]

    def test_the_gate_and_the_outline_and_a_carry_are_read_from_a_command(self, monkeypatch):
        answers = {
            "gate": (0, "OK  x: 5 citation(s), all verified"),
            "spec": (0, "aligned"),
            "carry": (0, "Carry (copy, dry run)"),
        }
        monkeypatch.setattr(discover, "run", lambda p, y, r, m, v, *a: answers[v])
        assert discover.gated(".", "py", "r", "x") == (True, 5)
        assert discover.parses(".", "py", "r", "b") is True
        assert discover.carries(".", "py", "r", "s", "t", "h") is True
        answers["gate"] = (1, "FAIL  x")
        answers["spec"] = (0, "1 problem(s) in spec.md")
        answers["carry"] = (1, "[error]")
        assert discover.gated(".", "py", "r", "x") == (False, 0)
        assert discover.parses(".", "py", "r", "b") is False
        assert discover.carries(".", "py", "r", "s", "t", "h") is False

    def test_a_carry_is_the_first_pair_a_dry_run_accepts_within_the_tries(
        self, tmp_path, monkeypatch
    ):
        make_project(tmp_path)
        monkeypatch.setattr(discover, "carries", lambda p, y, r, s, t, h: h == "Two")
        found = discover.pick_carry(
            tmp_path, "py", "r", ["content/drafts/survey/s.md"], ["t.md"], 9
        )
        assert found == {"source": "content/drafts/survey/s.md", "section": "Two", "target": "t.md"}
        none = discover.pick_carry(tmp_path, "py", "r", ["content/drafts/survey/s.md"], ["t.md"], 1)
        assert none is None
        assert discover.pick_carry(tmp_path, "py", "r", [], ["t.md"], 9) is None
        monkeypatch.setattr(discover, "carries", lambda p, y, r, s, t, h: False)
        assert (
            discover.pick_carry(tmp_path, "py", "r", ["content/drafts/survey/s.md"], ["t.md"], 9)
            is None
        )

    def test_a_citekey_is_the_first_one_a_draft_cites(self, tmp_path):
        make_project(tmp_path)
        draft = tmp_path / "content" / "drafts" / "survey" / "s.md"
        assert discover.citekey(tmp_path, "content/drafts/survey/s.md") is None
        draft.write_text("A claim [@alpha_2020; @beta_2021].\n")
        assert discover.citekey(tmp_path, "content/drafts/survey/s.md") == "alpha_2020"

    def test_a_figure_is_the_first_tikz_file_under_a_figures_folder(self, tmp_path):
        make_project(tmp_path)
        assert discover.figure(tmp_path) is None
        figures = tmp_path / "content" / "drafts" / "survey" / "figures"
        figures.mkdir()
        (figures / "loop.tex").write_text("x")
        assert discover.figure(tmp_path) == "content/drafts/survey/figures/loop.tex"

    def test_discovery_picks_a_focus_a_book_and_a_carry(self, tmp_path, monkeypatch):
        make_project(tmp_path)
        monkeypatch.setattr(discover, "gated", lambda p, y, r, rel: (True, 7))
        monkeypatch.setattr(discover, "parses", lambda p, y, r, b: True)
        monkeypatch.setattr(discover, "carries", lambda p, y, r, s, t, h: True)
        (tmp_path / "content" / "dossiers" / "books" / "b" / "ch").mkdir(parents=True)
        found = discover.discover(tmp_path, "py", "r")
        assert found["focus"] == "content/drafts/survey/s.md"
        assert found["citekey"] is None
        assert found["figure"] is None
        assert found["book"] == "content/drafts/books/b"
        assert found["carry"] == {
            "source": "content/drafts/survey/s.md",
            "section": "One",
            "target": "content/drafts/books/b/ch.md",
        }
        assert [r["genre"] for r in found["drafts"]] == [None, "survey"]

    def test_a_project_nothing_supports_gets_null_choices(self, tmp_path, monkeypatch):
        (tmp_path / "content" / "drafts").mkdir(parents=True)
        (tmp_path / "content" / "specs").mkdir()
        found = discover.discover(tmp_path, "py", "r")
        assert (found["focus"], found["book"], found["carry"]) == (None, None, None)
        assert found["citekey"] is None

    def test_an_unparsable_book_is_still_offered_when_it_is_the_only_one(
        self, tmp_path, monkeypatch
    ):
        make_project(tmp_path)
        monkeypatch.setattr(discover, "gated", lambda p, y, r, rel: (False, 0))
        monkeypatch.setattr(discover, "parses", lambda p, y, r, b: False)
        assert discover.discover(tmp_path, "py", "r")["book"] == "content/drafts/books/b"

    def test_the_copy_holds_only_what_the_tours_read(self, tmp_path):
        make_project(tmp_path / "real")
        discover.copy_of(tmp_path / "real", tmp_path / "copy")
        assert sorted(p.name for p in (tmp_path / "copy").iterdir()) == [
            "config.toml",
            "content",
            "papers",
        ]
        assert (tmp_path / "copy" / "content" / "ledger.sqlite").is_file()

    def test_main_writes_the_json_to_a_file_or_prints_it(self, tmp_path, monkeypatch, capsys):
        make_project(tmp_path / "real")
        monkeypatch.setattr(discover, "discover", lambda *a: {"focus": None})
        out = tmp_path / "d.json"
        argv = [str(tmp_path / "real"), "--py", "py", "--repo", "r"]
        assert discover.main([*argv, "--out", str(out)]) == 0
        assert json.loads(out.read_text()) == {"focus": None}
        assert discover.main(argv) == 0
        assert json.loads(capsys.readouterr().out) == {"focus": None}
