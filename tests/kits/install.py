import json
from pathlib import Path

import pytest


def webapp_build_project(root, monkeypatch, *, built=True, checkout=True):
    from chitragupta.core import webapp_build

    app, frontend = root / "app", root / "frontend"
    (frontend / "src").mkdir(parents=True)
    if checkout:
        (frontend / "package.json").write_text("{}", encoding="utf-8")
    app.mkdir()
    if built:
        (app / "index.html").write_text("<!doctype html>", encoding="utf-8")
    monkeypatch.setattr(webapp_build, "APP_DIR", app)
    monkeypatch.setattr(webapp_build, "FRONTEND_DIR", frontend)
    return app, frontend


def codex_launcher(root, program):
    (root / ".codex").mkdir()
    hooks = {"PostToolUse": [{"hooks": [{"type": "command", "command": f"{program} x.py"}]}]}
    (root / ".codex" / "hooks.json").write_text(json.dumps({"hooks": hooks}), encoding="utf-8")


def make_init_source(tmp_path: Path) -> Path:
    src = tmp_path / "source"
    (src / ".claude" / "skills" / "survey-writer").mkdir(parents=True)
    (src / ".claude" / "skills" / "survey-writer" / "SKILL.md").write_text(
        "# survey", encoding="utf-8"
    )
    (src / ".claude" / "hooks").mkdir(parents=True)
    (src / ".claude" / "hooks" / "session_start_hook.py").write_text("# hook", encoding="utf-8")
    (src / ".claude" / "settings.json").write_text("{}", encoding="utf-8")
    (src / "docs").mkdir()
    (src / "docs" / "CLI.md").write_text("# CLI", encoding="utf-8")
    (src / "assets" / "style").mkdir(parents=True)
    (src / "assets" / "style" / "acronyms.toml").write_text("PDF = []", encoding="utf-8")
    (src / "assets" / "style" / "acronyms.toml.example").write_text(
        'DT = "Digital Twin"\n', encoding="utf-8"
    )
    (src / "AGENTS.md").write_text("agent guidance", encoding="utf-8")
    (src / "CLAUDE.md").write_text("router", encoding="utf-8")
    (src / "SOUL.md").write_text("why", encoding="utf-8")
    (src / "README.md").write_text("readme", encoding="utf-8")
    (src / "DOCKER.md").write_text("running with docker", encoding="utf-8")
    make_agent_trees(src)
    (src / "config.toml.example").write_text(
        '[bib]\npath = "papers/bibliography.bib"\n', encoding="utf-8"
    )
    return src


def make_agent_trees(src: Path) -> None:
    files = {
        ".codex/hooks.json": '{"hooks": {}}',
        ".agents/skills/survey-writer/SKILL.md": "# survey, Codex wording",
        ".opencode/skills/survey-writer-opencode/SKILL.md": "# survey, OpenCode wording",
        ".opencode/opencode.json": "{}",
        ".opencode/plugins/chitragupta-gate.js": "// p",
        ".opencode/chitragupta/gate.js": "// g",
    }
    for rel, text in files.items():
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_text(text, encoding="utf-8")


@pytest.fixture
def init_source(tmp_path, monkeypatch):
    from chitragupta.core import init

    src = make_init_source(tmp_path)
    monkeypatch.setattr(init, "SOURCE_ROOT", src)
    return src


class RecordedRun:
    def __init__(self, returncode=0):
        self.returncode = returncode
        self.calls = []

    def __call__(self, command, **kwargs):
        self.calls.append((command, kwargs))
        return self
