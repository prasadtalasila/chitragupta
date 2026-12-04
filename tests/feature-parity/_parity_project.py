import os
import shutil
import subprocess
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.draft import dossier, spec
from chitragupta.core.policy import scope
from tests.conftest import REPO_ROOT, run_python

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
CLI_TIMEOUT = 120

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"

SURVEY = "content/drafts/dt-overview/survey.md"
TUTORIAL = "content/drafts/dt-overview/staleness-tutorial.md"
CHAPTER = "content/drafts/dt-overview/staleness-chapter.md"
TRUST = "content/drafts/dt-overview/trust-chapter.tex"
OUTLINED = "content/drafts/outlined.md"
PAPER = "content/drafts/paper.md"
BOOK = "content/drafts/twin-basics"
UNSIGNED = "content/drafts/unsigned"
BROKEN = "content/drafts/broken"
BOOK_TEX = "content/rendered/twin-basics/book.tex"

_CONTENT = config.CONTENT_DIR
_ROOTED = ("PROJECT_ROOT", "CONFIG_PATH", "BIB_FILE_PATH", "LOGS_DIR")


def point(monkeypatch, root: Path) -> None:
    home = config.PROJECT_ROOT
    for name in _ROOTED:
        monkeypatch.setattr(config, name, root / getattr(config, name).relative_to(home))
    for name, value in vars(config).copy().items():
        if isinstance(value, Path) and value.is_relative_to(_CONTENT):
            monkeypatch.setattr(config, name, root / "content" / value.relative_to(_CONTENT))
    monkeypatch.chdir(root)
    monkeypatch.delenv("CHITRAGUPTA_GATE_CALLER", raising=False)
    monkeypatch.delenv(scope.VARIABLE, raising=False)


def cli_env(root: Path, **extra: str) -> dict[str, str]:
    env = {**os.environ, "CHITRAGUPTA_PROJECT": str(root), **extra}
    for name in ("CHITRAGUPTA_GATE_CALLER", scope.VARIABLE, "CONFIG_PATH", "BIB_FILE"):
        env.pop(name, None)
    return env


def run_cli(root: Path, *argv: str, **extra: str) -> subprocess.CompletedProcess:
    return run_python(
        "-m",
        "chitragupta",
        *argv,
        cwd=root,
        env=cli_env(root, **extra),
        stdin=subprocess.DEVNULL,
        timeout=CLI_TIMEOUT,
    )


def _drafts_beside_the_sample(root: Path) -> None:
    outlined = root / OUTLINED
    outlined.write_text("# Outlined\n\n## Failure modes\n\ntext\n", encoding="utf-8")
    dossier.init(outlined, "survey", outline=True)
    (dossier.dossier_dir(outlined) / "outline.md").write_text(
        "## Failure modes\n\nbrief: text\n\nqueries:\n- drift\n", encoding="utf-8"
    )
    paper = root / PAPER
    paper.write_text("# Paper\n\n## One\n\ntext\n", encoding="utf-8")
    dossier.init(paper, "research-paper")


def _books_beside_the_sample(root: Path) -> None:
    shutil.copytree(config.SPECS_DIR / "twin-basics", config.SPECS_DIR / "unsigned")
    (config.SPECS_DIR / "unsigned" / "signoff.md").unlink()
    shutil.copytree(config.DRAFTS_DIR / "twin-basics", config.DRAFTS_DIR / "unsigned")
    spec.spec_path(root / BROKEN).parent.mkdir(parents=True)
    spec.spec_path(root / BROKEN).write_text("# Book\n\n## Part I\n", encoding="utf-8")
    (root / BOOK_TEX).parent.mkdir(parents=True)
    shutil.copyfile(root / TRUST, root / BOOK_TEX)


def build(root: Path, monkeypatch) -> Path:
    shutil.copytree(SAMPLE, root)
    shutil.copyfile(REPO_ROOT / "config.toml", root / "config.toml")
    point(monkeypatch, root)
    _drafts_beside_the_sample(root)
    _books_beside_the_sample(root)
    done = run_cli(root, "corpus", "sync")
    assert done.returncode == 0, done.stderr
    return root
