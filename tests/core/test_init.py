import json
from pathlib import Path
import re
import sys

import pytest

import chitragupta.core.init as init
from chitragupta.core import terminal_profile
import scripts.release as release
from tests.conftest import run_python

POLICY = ".opencode/chitragupta/policy.json"
PLUGIN = ".opencode/plugins/chitragupta-policy.js"


@pytest.fixture
def source(init_source):
    return init_source


class TestScaffold:
    def test_writes_every_top_level_entry(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        assert {p.name for p in dest.iterdir()} == init.TOP_LEVEL

    def test_the_acronyms_example_seeds_the_projects_own_vocabulary(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        assert (dest / "content" / "acronyms.toml").read_text(encoding="utf-8") == (
            source / "assets" / "style" / "acronyms.toml.example"
        ).read_text(encoding="utf-8")

    def test_a_projects_acronyms_file_survives_a_rerun(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        (dest / "content" / "acronyms.toml").write_text('MINE = "my own"\n', encoding="utf-8")
        report = init.scaffold(dest)
        assert (dest / "content" / "acronyms.toml").read_text(
            encoding="utf-8"
        ) == 'MINE = "my own"\n'
        assert any("exists, unchanged" in line and "acronyms.toml" in line for line in report)

    def test_config_toml_example_becomes_config_toml(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        assert (dest / "config.toml").read_text(encoding="utf-8") == (
            source / "config.toml.example"
        ).read_text(encoding="utf-8")

    def test_nested_files_land_at_the_matching_relative_path(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        got = dest / ".claude" / "skills" / "survey-writer" / "SKILL.md"
        assert got.read_text(encoding="utf-8") == "# survey"

    def test_pycache_is_never_copied(self, source, tmp_path):
        pycache = source / ".claude" / "hooks" / "__pycache__"
        pycache.mkdir()
        (pycache / "session_start_hook.cpython-313.pyc").write_bytes(b"\x00")
        dest = tmp_path / "project"
        report = init.scaffold(dest)
        assert not (dest / ".claude" / "hooks" / "__pycache__").exists()
        assert not any("__pycache__" in line for line in report)

    def test_empty_content_and_papers_dirs_are_created(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        for rel in init.EMPTY_DIRS:
            d = dest / rel
            assert d.is_dir()
            assert list(d.iterdir()) == []

    def test_a_second_run_changes_nothing_and_says_so(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        (dest / "AGENTS.md").write_text("the user's own edit", encoding="utf-8")
        report = init.scaffold(dest)
        assert (dest / "AGENTS.md").read_text(encoding="utf-8") == "the user's own edit"
        assert any("exists, unchanged" in line and "AGENTS.md" in line for line in report)

    def test_force_overwrites_and_names_every_file_it_touches(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        (dest / "AGENTS.md").write_text("the user's own edit", encoding="utf-8")
        report = init.scaffold(dest, force=True)
        assert (dest / "AGENTS.md").read_text(encoding="utf-8") == "agent guidance"
        assert any("overwrote" in line and "AGENTS.md" in line for line in report)

    def test_force_never_deletes_a_file_the_manifest_does_not_own(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        mine = dest / ".claude" / "skills" / "my-own-skill" / "SKILL.md"
        mine.parent.mkdir(parents=True)
        mine.write_text("# mine", encoding="utf-8")
        init.scaffold(dest, force=True)
        assert mine.read_text(encoding="utf-8") == "# mine"

    def test_an_upgrade_leaves_the_authors_cards_and_their_reports_alone(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        mine = [
            dest / "content" / "profiles" / "readers" / "cards" / "mine.md",
            dest / "content" / "review" / "book" / "ch-one.reader.json",
        ]
        for path in mine:
            path.parent.mkdir(parents=True)
            path.write_bytes(b"# Mine\r\n")
        report = init.scaffold(dest, force=True)
        assert [path.read_bytes() for path in mine] == [b"# Mine\r\n"] * 2
        assert not any(path.name in line for path in mine for line in report)

    def test_dry_run_writes_nothing(self, source, tmp_path):
        dest = tmp_path / "project"
        report = init.scaffold(dest, dry_run=True)
        assert not dest.exists()
        assert any("would create" in line for line in report)

    def test_dry_run_reports_the_same_tree_a_real_run_writes(self, source, tmp_path):
        dry_dest = tmp_path / "dry"
        real_dest = tmp_path / "real"
        dry_report = init.scaffold(dry_dest, dry_run=True)
        real_report = init.scaffold(real_dest)
        dry_paths = {line.split(": ", 1)[1] for line in dry_report}
        real_paths = {line.split(": ", 1)[1] for line in real_report}
        assert {p.replace(str(dry_dest), "") for p in dry_paths} == {
            p.replace(str(real_dest), "") for p in real_paths
        }

    def test_dry_run_on_an_existing_project_reports_would_overwrite(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        report = init.scaffold(dest, force=True, dry_run=True)
        assert any("would overwrite" in line and "AGENTS.md" in line for line in report)
        assert (dest / "AGENTS.md").read_text(encoding="utf-8") == "agent guidance"


class TestBuildInit:
    def test_the_report_is_the_scaffolds_line_for_line(self, source, tmp_path):
        payload = init.build_init(tmp_path / "a", dry_run=True)
        assert payload == {"report": init.scaffold(tmp_path / "a", dry_run=True)}

    def test_it_writes_what_scaffold_writes(self, source, tmp_path):
        dest = tmp_path / "project"
        init.build_init(dest)
        (dest / "AGENTS.md").write_text("mine", encoding="utf-8")
        report = init.build_init(dest, force=True)["report"]
        assert f"overwrote: {dest / 'AGENTS.md'}" in report
        assert (dest / "AGENTS.md").read_text(encoding="utf-8") == "agent guidance"

    def test_a_refusal_leaves_the_builder_before_anything_is_written(self, source, tmp_path):
        dest = tmp_path / "project"
        (dest / "chitragupta").mkdir(parents=True)
        with pytest.raises(init.ScaffoldTargetUnsafe):
            init.build_init(dest)
        assert [p.name for p in dest.iterdir()] == ["chitragupta"]


class TestManifestAgreesWithTheReleaseZip:
    def test_the_named_differences_are_exactly_the_gap(self):
        zip_top_level = {
            p.split("/", 1)[0] for p in release.tracked_files()
        } | release.EMPTY_TOP_LEVEL
        # init writes config.toml from the example, which the zip holds alone.
        written = zip_top_level | {init.CONFIG_DEST}
        assert written - init.TOP_LEVEL == init.DELIBERATE_DIFFERENCES
        assert init.TOP_LEVEL - written == set()


class TestScaffoldedDocLinksResolve:
    LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")

    def test_every_relative_markdown_link_resolves(self, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)

        md_files = sorted(dest.rglob("*.md"))
        assert md_files, (
            "scaffolded project has no .md files at all -- init.scaffold() "
            "is broken in a way that would make every assertion below pass "
            "vacuously"
        )

        broken = []
        for md_file in md_files:
            text = md_file.read_text(encoding="utf-8")
            for text_, target in self.LINK_RE.findall(text):
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                target_path = target.split("#", 1)[0]
                if not target_path or "content/" in target_path:
                    continue
                if not (md_file.parent / target_path).resolve().exists():
                    broken.append(f"{md_file.relative_to(dest)}: [{text_}]({target})")

        assert not broken, (
            "Dangling relative Markdown link(s) in a scaffolded project "
            "(target not among init's COPY_VERBATIM):\n" + "\n".join(broken)
        )


class TestAnIncompleteInstallationRefuses:
    def test_a_missing_source_refuses_before_writing_anything(self, tmp_path, monkeypatch):
        monkeypatch.setattr(init, "SOURCE_ROOT", tmp_path / "nowhere")
        dest = tmp_path / "project"
        with pytest.raises(init.ScaffoldSourceMissing) as raised:
            init.scaffold(dest)
        assert ".claude" in str(raised.value)
        assert not dest.exists()

    def test_the_missing_names_are_all_reported_not_just_the_first(self, tmp_path, monkeypatch):
        source = tmp_path / "partial"
        (source / ".claude").mkdir(parents=True)
        (source / ".claude" / "settings.json").write_text("{}", encoding="utf-8")
        monkeypatch.setattr(init, "SOURCE_ROOT", source)
        with pytest.raises(init.ScaffoldSourceMissing) as raised:
            init.scaffold(tmp_path / "project")
        message = str(raised.value)
        assert "docs" in message and "AGENTS.md" in message
        assert ".claude" not in message

    def test_dry_run_refuses_too(self, tmp_path, monkeypatch):
        monkeypatch.setattr(init, "SOURCE_ROOT", tmp_path / "nowhere")
        with pytest.raises(init.ScaffoldSourceMissing):
            init.scaffold(tmp_path / "project", dry_run=True)


class TestADirectoryThatWouldShadowThePackageRefuses:
    @pytest.mark.parametrize("name", ["chitragupta", "chitragupta.py"])
    def test_refuses_before_writing_anything(self, source, tmp_path, name):
        dest = tmp_path / "project"
        dest.mkdir()
        if name.endswith(".py"):
            (dest / name).write_text("", encoding="utf-8")
        else:
            (dest / name).mkdir()
        with pytest.raises(init.ScaffoldTargetUnsafe) as raised:
            init.scaffold(dest)
        assert name in str(raised.value)
        assert sorted(p.name for p in dest.iterdir()) == [name]

    @pytest.mark.parametrize("flags", [{"force": True}, {"dry_run": True}])
    def test_neither_force_nor_dry_run_gets_past_it(self, source, tmp_path, flags):
        dest = tmp_path / "project"
        (dest / "chitragupta").mkdir(parents=True)
        with pytest.raises(init.ScaffoldTargetUnsafe):
            init.scaffold(dest, **flags)


UNSAFE_RUN = re.compile(r"(?<!-P)\s(-m\s+chitragupta\b|-c\s)")


class TestScaffoldedProseSaysDashP:
    COMMANDS = (
        "Run `python -m chitragupta.draft gate x.md`, then `python\n"
        "  -m chitragupta.corpus sync`, or `.venv-full/bin/python -m chitragupta.review`"
        ' or `python3 -m chitragupta.corpus ledger` or `python -c "import chitragupta"`.'
        " Not `python -m pytest`, and `python -P -m chitragupta.draft` stays as it is.\n"
    )
    SAFE = (
        "Run `python -P -m chitragupta.draft gate x.md`, then `python\n"
        "  -P -m chitragupta.corpus sync`, or `.venv-full/bin/python -P -m chitragupta.review`"
        ' or `python3 -P -m chitragupta.corpus ledger` or `python -P -c "import chitragupta"`.'
        " Not `python -m pytest`, and `python -P -m chitragupta.draft` stays as it is.\n"
    )
    REWRITTEN = (
        ".claude/skills/survey-writer/SKILL.md",
        ".claude/agents/writer.md",
        ".agents/skills/survey-writer/SKILL.md",
        ".opencode/skills/survey-writer-opencode/SKILL.md",
        "AGENTS.md",
        "docs/CONFIG.md",
        "README.md",
    )
    LEFT_ALONE = (*init.KEEPS_PLAIN_M, ".claude/hooks/session_start_hook.py")

    @pytest.fixture
    def commands(self, source):
        for rel in (*self.REWRITTEN, *self.LEFT_ALONE):
            (source / rel).parent.mkdir(parents=True, exist_ok=True)
            (source / rel).write_text(self.COMMANDS, encoding="utf-8")
        return source

    def test_prose_gets_dash_p_and_nothing_else_changes(self, commands, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        for rel in self.REWRITTEN:
            assert (dest / rel).read_text(encoding="utf-8") == self.SAFE, rel
        for rel in self.LEFT_ALONE:
            assert (dest / rel).read_text(encoding="utf-8") == self.COMMANDS, rel

    def test_force_overwrites_with_the_same_rewrite(self, commands, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        skill = dest / self.REWRITTEN[0]
        skill.write_text(self.COMMANDS, encoding="utf-8")
        init.scaffold(dest, force=True)
        assert skill.read_text(encoding="utf-8") == self.SAFE

    def test_line_endings_and_non_ascii_survive(self, source, tmp_path):
        skill = source / self.REWRITTEN[0]
        skill.write_bytes("Gate — `python -m chitragupta.draft gate`\r\n".encode("utf-8"))
        dest = tmp_path / "project"
        init.scaffold(dest)
        assert (dest / self.REWRITTEN[0]).read_bytes() == (
            "Gate — `python -P -m chitragupta.draft gate`\r\n".encode("utf-8")
        )

    def test_no_real_scaffolded_prose_keeps_a_plain_run(self, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        unsafe = [
            f"{path.relative_to(dest)}: {match.group(0)!r}"
            for path in sorted(dest.rglob("*.md"))
            if init.gets_dash_p(init.SOURCE_ROOT / path.relative_to(dest))
            for match in UNSAFE_RUN.finditer(path.read_text(encoding="utf-8"))
        ]
        assert not unsafe, "\n".join(unsafe)

    def test_a_package_planted_after_init_is_not_what_a_skill_runs(self, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        skill = (dest / ".claude/skills/survey-writer/SKILL.md").read_text(encoding="utf-8")
        flag, module = re.search(r"python (-P )?-m (chitragupta\.draft)\b", skill).groups()
        sentinel = tmp_path / "planted-ran"
        (dest / "chitragupta").mkdir()
        (dest / "chitragupta" / "__init__.py").write_text(
            f"open({str(sentinel)!r}, 'w').close()\nraise SystemExit(3)\n", encoding="utf-8"
        )
        safe = run_python(*([flag.strip()] if flag else []), "-m", module, "--help", cwd=dest)
        assert safe.returncode == 0, safe.stderr
        assert not sentinel.exists()
        plain = run_python("-m", "chitragupta.draft", "--help", cwd=dest)
        assert plain.returncode == 3
        assert sentinel.exists()


class TestHarnesses:
    def test_codex_gets_its_own_skills_where_it_reads_them(self, source, tmp_path):
        init.scaffold(tmp_path)
        copied = tmp_path / ".agents" / "skills" / "survey-writer" / "SKILL.md"
        assert copied.read_text(encoding="utf-8") == "# survey, Codex wording"

    def test_opencode_gets_its_own_skills_and_the_deny_list(self, source, tmp_path):
        init.scaffold(tmp_path)
        assert (tmp_path / ".opencode" / "skills" / "survey-writer-opencode" / "SKILL.md").is_file()
        assert (tmp_path / ".opencode" / "opencode.json").is_file()

    def test_no_harness_gets_a_developer_only_skill(self, source, tmp_path):
        marked = "---\nname: {}\nmetadata:\n  audience: developer\n---\n"
        for rel in (
            ".claude/skills/demo-recorder",
            ".agents/skills/demo-recorder",
            ".opencode/skills/demo-recorder-opencode",
        ):
            (source / rel / "scripts").mkdir(parents=True)
            (source / rel / "SKILL.md").write_text(marked.format(Path(rel).name), encoding="utf-8")
            (source / rel / "scripts" / "tour.sh").write_text("#!", encoding="utf-8")
        project = tmp_path / "project"
        report = init.scaffold(project)
        assert not any("demo-recorder" in line for line in report)
        assert not any("demo-recorder" in p.as_posix() for p in project.rglob("*"))
        assert (project / ".agents" / "skills" / "survey-writer" / "SKILL.md").is_file()

    def test_a_checkouts_worktrees_are_never_scaffolded(self, source, tmp_path):
        nested = source / ".claude" / "worktrees" / "wt" / ".claude" / "skills" / "x"
        nested.mkdir(parents=True)
        (nested / "SKILL.md").write_text("# x", encoding="utf-8")
        report = init.scaffold(tmp_path / "project")
        assert not any(".claude/worktrees" in line for line in report)
        assert not (tmp_path / "project" / ".claude" / "worktrees").exists()
        assert (tmp_path / "project" / ".claude" / "skills" / "survey-writer").is_dir()

    def test_codex_adds_its_hooks_beside_the_shared_scripts(self, source, tmp_path):
        init.scaffold(tmp_path)
        assert (tmp_path / ".codex" / "hooks.json").is_file()
        assert (tmp_path / ".claude" / "hooks" / "session_start_hook.py").is_file()

    def test_opencode_adds_its_plugin_and_helpers(self, source, tmp_path):
        init.scaffold(tmp_path)
        assert (tmp_path / ".opencode" / "plugins" / "chitragupta-gate.js").is_file()
        assert (tmp_path / ".opencode" / "chitragupta" / "gate.js").is_file()
        assert (tmp_path / ".claude" / "skills").is_dir()

    def test_a_source_missing_a_harness_tree_is_refused(self, source, tmp_path):
        import shutil

        shutil.rmtree(source / ".codex")
        with pytest.raises(init.ScaffoldSourceMissing, match=".codex"):
            init.scaffold(tmp_path / "p")
        assert not (tmp_path / "p").exists()


def _json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _here(dest):
    return sys.executable, dest.resolve()


HOOKED = (".claude/settings.json", ".codex/hooks.json")
REPO = Path(__file__).resolve().parents[2]


def _write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


@pytest.fixture
def shipped(source):
    for rel in HOOKED:
        (source / rel).write_bytes((REPO / rel).read_bytes())
    return source


OWN_HOOK = {"matcher": "Bash", "hooks": [{"type": "command", "command": "my-own-check"}]}
LEFT = "left without the hooks and terminal policy: {} (run chitragupta init again to add it)"


class TestTerminalPolicy:
    def test_init_writes_every_harness_with_the_profile(self, source, tmp_path):
        dest = tmp_path / "project"
        report = init.scaffold(dest)
        assert (dest / ".codex" / "hooks.json").is_file()
        assert (dest / ".agents").is_dir()
        assert (dest / ".opencode" / "plugins" / "chitragupta-policy.js").is_file()
        for rel in terminal_profile.PROFILED:
            want = terminal_profile.merged(rel, _json(source / rel), *_here(dest))
            assert _json(dest / rel) == want, rel
            assert f"added the hooks and terminal policy: {dest / rel}" in report
        for rel, data in terminal_profile.extra_files(*_here(dest)).items():
            assert (dest / rel).read_bytes() == data, rel

    def test_the_hook_runs_this_interpreter_from_this_project(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        text = (dest / ".claude" / "settings.json").read_text(encoding="utf-8")
        assert terminal_profile.MARKER in text
        assert json.dumps(terminal_profile.hook_command("claude", *_here(dest)))[1:-1] in text
        policy = _json(dest / POLICY)
        assert policy["argv"][0] == sys.executable
        assert policy["argv"][-1] == str(dest.resolve())

    def test_a_rerun_changes_nothing_and_asks_nothing(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        before = {rel: (dest / rel).read_bytes() for rel in (*terminal_profile.PROFILED, POLICY)}
        asked = []
        report = init.scaffold(dest, confirm=asked.append)
        assert asked == []
        assert not any("terminal policy" in line for line in report)
        assert f"exists, unchanged: {dest / POLICY}" in report
        assert {rel: (dest / rel).read_bytes() for rel in before} == before

    def test_existing_config_kept_without_confirmation(self, source, tmp_path):
        dest = tmp_path / "project"
        settings = dest / ".claude" / "settings.json"
        settings.parent.mkdir(parents=True)
        mine = {"hooks": {"PreToolUse": [OWN_HOOK]}}
        settings.write_text(json.dumps(mine), encoding="utf-8")
        asked = []
        report = init.scaffold(dest, confirm=lambda path: asked.append(path) or False)
        assert asked == [settings]
        assert _json(settings) == mine
        assert LEFT.format(settings) in report

    def test_existing_config_merged_with_confirmation(self, source, tmp_path):
        dest = tmp_path / "project"
        settings = dest / ".claude" / "settings.json"
        settings.parent.mkdir(parents=True)
        mine = {"hooks": {"PreToolUse": [OWN_HOOK]}}
        settings.write_text(json.dumps(mine), encoding="utf-8")
        report = init.scaffold(dest, confirm=lambda _: True)
        got = _json(settings)
        assert got == terminal_profile.merged(".claude/settings.json", mine, *_here(dest))
        assert got["hooks"]["PreToolUse"][0] == OWN_HOOK
        assert f"added the hooks and terminal policy: {settings}" in report

    @pytest.mark.parametrize("rel", HOOKED)
    def test_an_existing_config_gets_the_shipped_hooks_with_confirmation(
        self, shipped, tmp_path, rel
    ):
        dest = tmp_path / "project"
        mine = {"hooks": {"PreToolUse": [OWN_HOOK], "PostToolUse": [OWN_HOOK]}, "model": "x"}
        _write(dest / rel, mine)
        report = init.scaffold(dest, confirm=lambda _: True)
        got = _json(dest / rel)
        want = terminal_profile.with_shipped_hooks(rel, mine, _json(shipped / rel))
        assert got == terminal_profile.merged(rel, want, *_here(dest))
        assert got["hooks"]["PreToolUse"][0] == OWN_HOOK
        assert got["hooks"]["PostToolUse"][0] == OWN_HOOK
        assert got["model"] == "x"
        assert list(got)[:2] == ["hooks", "model"]
        text = (dest / rel).read_text(encoding="utf-8")
        for script in ("citation_gate_hook.py", "session_start_hook.py", "token_hook.py"):
            assert text.count(script) == 1, script
        assert f"added the hooks and terminal policy: {dest / rel}" in report

    @pytest.mark.parametrize("rel", HOOKED)
    def test_a_second_run_on_a_merged_config_asks_nothing_and_writes_nothing(
        self, shipped, tmp_path, rel
    ):
        dest = tmp_path / "project"
        _write(dest / rel, {"hooks": {"PostToolUse": [OWN_HOOK]}})
        init.scaffold(dest, confirm=lambda _: True)
        before = (dest / rel).read_bytes()
        stamp = (dest / rel).stat().st_mtime_ns
        asked = []
        report = init.scaffold(dest, confirm=asked.append)
        assert asked == []
        assert not any("terminal policy" in line for line in report)
        assert (dest / rel).read_bytes() == before
        assert (dest / rel).stat().st_mtime_ns == stamp

    @pytest.mark.parametrize("rel", HOOKED)
    def test_an_existing_config_declined_gets_neither_hooks_nor_policy(
        self, shipped, tmp_path, rel
    ):
        dest = tmp_path / "project"
        mine = {"hooks": {"PostToolUse": [OWN_HOOK]}}
        _write(dest / rel, mine)
        before = (dest / rel).read_bytes()
        asked = []
        report = init.scaffold(dest, confirm=lambda path: asked.append(path) or False)
        assert asked.count(dest / rel) == 1
        assert (dest / rel).read_bytes() == before
        assert LEFT.format(dest / rel) in report

    @pytest.mark.parametrize("rel", HOOKED)
    def test_a_config_holding_only_the_policy_is_asked_about_the_hooks(
        self, shipped, tmp_path, rel
    ):
        dest = tmp_path / "project"
        _write(dest / rel, terminal_profile.merged(rel, {}, *_here(dest)))
        asked = []
        init.scaffold(dest, confirm=lambda path: asked.append(path) or True)
        assert dest / rel in asked
        assert "citation_gate_hook.py" in (dest / rel).read_text(encoding="utf-8")

    def test_a_shipped_file_that_cannot_be_read_leaves_the_config_alone(self, shipped, tmp_path):
        dest = tmp_path / "project"
        rel = HOOKED[1]
        _write(dest / rel, {})
        (shipped / rel).write_text("{not json", encoding="utf-8")
        report = init.scaffold(dest, confirm=lambda _: True)
        assert _json(dest / rel) == {}
        assert any(
            line.startswith(f"left without the hooks and terminal policy: {dest / rel} (")
            for line in report
        )

    def test_the_default_confirm_says_no(self, source, tmp_path):
        dest = tmp_path / "project"
        hooks = dest / ".codex" / "hooks.json"
        hooks.parent.mkdir(parents=True)
        hooks.write_text("{}", encoding="utf-8")
        report = init.scaffold(dest)
        assert _json(hooks) == {}
        assert LEFT.format(hooks) in report

    def test_declining_opencode_leaves_out_its_plugin_and_policy_file(self, source, tmp_path):
        dest = tmp_path / "project"
        config = dest / ".opencode" / "opencode.json"
        config.parent.mkdir(parents=True)
        config.write_text("{}", encoding="utf-8")
        report = init.scaffold(dest, confirm=lambda path: path != config)
        assert _json(config) == {}
        assert not (dest / PLUGIN).exists()
        assert not (dest / POLICY).exists()
        for path in (config, dest / PLUGIN, dest / POLICY):
            assert LEFT.format(path) in report
        assert (
            f"added the hooks and terminal policy: {dest / '.claude' / 'settings.json'}" in report
        )

    def test_declining_another_harness_still_writes_the_opencode_files(self, source, tmp_path):
        dest = tmp_path / "project"
        hooks = dest / ".codex" / "hooks.json"
        hooks.parent.mkdir(parents=True)
        hooks.write_text("{}", encoding="utf-8")
        init.scaffold(dest)
        assert (dest / PLUGIN).is_file()
        assert (dest / POLICY).is_file()

    def test_force_merges_the_overwritten_file_silently(self, source, tmp_path):
        dest = tmp_path / "project"
        settings = dest / ".claude" / "settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text(json.dumps({"hooks": {"PreToolUse": [OWN_HOOK]}}), encoding="utf-8")
        asked = []
        report = init.scaffold(dest, force=True, confirm=asked.append)
        assert asked == []
        assert _json(settings) == terminal_profile.merged(
            ".claude/settings.json", _json(source / ".claude" / "settings.json"), *_here(dest)
        )
        assert f"added the hooks and terminal policy: {settings}" in report

    @pytest.mark.parametrize(
        ("text", "reason"),
        [
            ("{not json", "not valid JSON: "),
            ('{"hooks": []}', ".codex/hooks.json: `hooks` is not a dict; left as it is"),
        ],
    )
    def test_an_unmergeable_file_is_left_untouched(self, source, tmp_path, text, reason):
        dest = tmp_path / "project"
        hooks = dest / ".codex" / "hooks.json"
        hooks.parent.mkdir(parents=True)
        hooks.write_text(text, encoding="utf-8")
        report = init.scaffold(dest, confirm=lambda _: True)
        assert hooks.read_text(encoding="utf-8") == text
        line = next(
            line
            for line in report
            if line.startswith(f"left without the hooks and terminal policy: {hooks} (")
        )
        assert reason in line

    def test_dry_run_writes_nothing_and_says_what_it_would_add(self, source, tmp_path):
        dest = tmp_path / "project"
        asked = []
        report = init.scaffold(dest, dry_run=True, confirm=asked.append)
        assert not dest.exists()
        assert asked == []
        for rel in (*terminal_profile.PROFILED, POLICY):
            assert f"would add the hooks and terminal policy: {dest / rel}" in report
        assert f"would create: {dest / PLUGIN}" in report

    def test_dry_run_on_an_existing_config_asks_nothing(self, source, tmp_path):
        dest = tmp_path / "project"
        settings = dest / ".claude" / "settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text("{}", encoding="utf-8")
        asked = []
        report = init.scaffold(dest, dry_run=True, confirm=asked.append)
        assert asked == []
        assert _json(settings) == {}
        assert f"would ask to add the hooks and terminal policy: {settings}" in report

    def test_an_unreadable_config_is_reported_not_raised(self, source, tmp_path):
        dest = tmp_path / "project"
        settings = dest / ".claude" / "settings.json"
        settings.mkdir(parents=True)
        report = init.scaffold(dest, confirm=lambda _: True)
        assert settings.is_dir()
        assert any(
            line.startswith(f"left without the hooks and terminal policy: {settings} (")
            for line in report
        )

    def test_a_source_missing_a_profiled_file_is_reported_not_raised(self, source, tmp_path):
        (source / ".codex" / "hooks.json").unlink()
        dest = tmp_path / "project"
        report = init.scaffold(dest)
        hooks = dest / ".codex" / "hooks.json"
        assert not hooks.exists()
        assert any(
            line.startswith(f"left without the hooks and terminal policy: {hooks} (")
            for line in report
        )
        assert terminal_profile.MARKER in (dest / ".claude" / "settings.json").read_text(
            encoding="utf-8"
        )

    def test_a_failed_write_leaves_the_config_whole(self, source, tmp_path, monkeypatch):
        dest = tmp_path / "project"
        settings = dest / ".claude" / "settings.json"
        settings.parent.mkdir(parents=True)
        settings.write_text('{"permissions": {}}', encoding="utf-8")

        def torn(path, data):
            raise OSError("disk full")

        monkeypatch.setattr(init, "write_atomically", torn)
        with pytest.raises(OSError, match="disk full"):
            init.scaffold(dest, confirm=lambda _: True)
        assert settings.read_text(encoding="utf-8") == '{"permissions": {}}'

    def test_a_moved_interpreter_rewrites_policy_json_only_when_confirmed(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        policy = dest / POLICY
        policy.write_text('{"argv": ["/gone/python"]}\n', encoding="utf-8")
        report = init.scaffold(dest)
        assert _json(policy) == {"argv": ["/gone/python"]}
        assert LEFT.format(policy) in report
        report = init.scaffold(dest, confirm=lambda _: True)
        assert policy.read_bytes() == terminal_profile.extra_files(*_here(dest))[POLICY]
        assert f"added the hooks and terminal policy: {policy}" in report

    def test_the_plugin_is_written_like_any_other_file(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        plugin = dest / PLUGIN
        plugin.write_text("// mine", encoding="utf-8")
        assert f"exists, unchanged: {plugin}" in init.scaffold(dest)
        assert plugin.read_text(encoding="utf-8") == "// mine"
        assert f"would overwrite: {plugin}" in init.scaffold(dest, force=True, dry_run=True)
        assert f"overwrote: {plugin}" in init.scaffold(dest, force=True)
        assert plugin.read_bytes() == terminal_profile.PLUGIN.read_bytes()

    def test_repo_trees_carry_no_terminal_policy(self):
        for rel in terminal_profile.PROFILED:
            text = (init.SOURCE_ROOT / rel).read_text(encoding="utf-8")
            assert terminal_profile.MARKER not in text, rel
        for rel in terminal_profile.extra_files(None, None):
            assert not (init.SOURCE_ROOT / rel).exists(), rel


class TestSkillReferencesReachEveryHarness:
    REFERENCES = (
        ".claude/skills/deep-research/references/report.md",
        ".claude/skills/figure-drawer/references/figures.md",
    )

    def test_every_harness_gets_the_references_with_dash_p(self, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        for rel in self.REFERENCES:
            text = (dest / rel).read_text(encoding="utf-8")
            assert "python -P -m chitragupta" in text, rel
            assert not UNSAFE_RUN.search(text), rel
        assert not list(dest.rglob("reference.md"))


class TestTheCommentedExample:
    def test_init_writes_the_example_beside_config_toml(self, source, tmp_path):
        dest = tmp_path / "project"
        init.scaffold(dest)
        example = (dest / "config.toml.example").read_text(encoding="utf-8")
        assert example == (dest / "config.toml").read_text(encoding="utf-8")
        assert example == (init.SOURCE_ROOT / "config.toml.example").read_text(encoding="utf-8")

    def test_a_dry_run_lists_both_and_writes_neither(self, source, tmp_path):
        dest = tmp_path / "project"
        report = "\n".join(init.scaffold(dest, dry_run=True))
        assert "config.toml.example" in report
        assert not dest.exists()
