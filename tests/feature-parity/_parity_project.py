import contextlib
import multiprocessing
import os
import shutil
import subprocess
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.draft import dossier, spec
from chitragupta.core.policy import scope
from tests.citations_project import SOURCE, plant_network
from tests.conftest import REPO_ROOT, run_python
from tests.lock_holder import hold

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
CLI_TIMEOUT = 120
# Windows' CI leg has no Vale: there a style measurement refuses on both sides alike.
VALE = shutil.which("vale") is not None
HOLDER_TIMEOUT = 30

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"
INTEROP = "sample_std_interop_2021"
SYNC_TITLE = "State Synchronisation Strategies for Operational Digital Twins"

SURVEY = "content/drafts/dt-overview/survey.md"
TUTORIAL = "content/drafts/dt-overview/staleness-tutorial.md"
CHAPTER = "content/drafts/dt-overview/staleness-chapter.md"
TRUST = "content/drafts/dt-overview/trust-chapter.tex"
OUTLINED = "content/drafts/outlined.md"
PAPER = "content/drafts/paper.md"
TABLED = "content/drafts/tabled.md"
DIGESTED = "content/drafts/digested.md"
BOOK = "content/drafts/twin-basics"
UNSIGNED = "content/drafts/unsigned"
BROKEN = "content/drafts/broken"
BOOK_TEX = "content/rendered/twin-basics/book.tex"
BOOK_UNIT = "content/drafts/twin-basics/ch-staleness.md"
FIGURES = "content/drafts/dt-overview/figures"
CURRENT = f"{FIGURES}/current.tex"
STALE = f"{FIGURES}/stale.tex"
HOUSE_START = "% >>> chitragupta figure style"
HOUSE_END = "% >>> end chitragupta figure style <<<\n"

_CONTENT = config.CONTENT_DIR
_ROOTED = ("PROJECT_ROOT", "CONFIG_PATH", "BIB_FILE_PATH", "CITATION_NETWORK_PATH", "LOGS_DIR")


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
    env = {**os.environ, "CHITRAGUPTA_PROJECT": str(root)}
    for name in ("CHITRAGUPTA_GATE_CALLER", scope.VARIABLE, "CONFIG_PATH", "BIB_FILE"):
        env.pop(name, None)
    return {**env, **extra}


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
    tabled = root / TABLED
    tabled.write_text(
        "# Tabled\n\n## Cites\n\nSee <!-- tableref: values -->.\n\n## Holds\n\n"
        "| a | b |\n| --- | --- |\n| 1 | 2 |\n\n: Values.\n<!-- table: values -->\n",
        encoding="utf-8",
    )
    dossier.init(tabled, "survey")
    digested = root / DIGESTED
    digested.write_text("# Digest\n\n## One\n\ntext\n", encoding="utf-8")
    dossier.init(digested, "digest")


def _books_beside_the_sample(root: Path) -> None:
    shutil.copytree(config.SPECS_DIR / "twin-basics", config.SPECS_DIR / "unsigned")
    (config.SPECS_DIR / "unsigned" / "signoff.md").unlink()
    shutil.copytree(config.DRAFTS_DIR / "twin-basics", config.DRAFTS_DIR / "unsigned")
    spec.spec_path(root / BROKEN).parent.mkdir(parents=True)
    spec.spec_path(root / BROKEN).write_text("# Book\n\n## Part I\n", encoding="utf-8")
    (root / BOOK_TEX).parent.mkdir(parents=True)
    shutil.copyfile(root / TRUST, root / BOOK_TEX)


def _figures_beside_the_sample(root: Path) -> None:
    for name in ("current", "stale"):
        done = run_cli(root, "figure", "new", FIGURES, name, "--layout", "pipeline")
        assert done.returncode == 0, done.stderr
    stale = root / STALE
    text = stale.read_text(encoding="utf-8")
    start, end = text.index(HOUSE_START), text.index(HOUSE_END) + len(HOUSE_END)
    stale.write_text(text[:start] + text[end:], encoding="utf-8")


def build(root: Path, monkeypatch) -> Path:
    shutil.copytree(SAMPLE, root)
    shutil.copyfile(REPO_ROOT / "config.toml", root / "config.toml")
    point(monkeypatch, root)
    _drafts_beside_the_sample(root)
    _books_beside_the_sample(root)
    _figures_beside_the_sample(root)
    done = run_cli(root, "corpus", "sync")
    assert done.returncode == 0, done.stderr
    if VALE:
        done = run_cli(root, "draft", "dossier", "style", OUTLINED, "--from", f"{OVERVIEW},{SYNC}")
        assert done.returncode == 0, done.stderr
    plant_network()
    return root


def _no_network() -> None:
    config.CITATION_NETWORK_PATH.unlink()


def _unusable_network() -> None:
    plant_network(SOURCE.replace("version=1", "version=2"))


def _older_bibliography() -> None:
    with open(config.BIB_FILE_PATH, "a", encoding="utf-8") as bib:
        bib.write("\n% edited since\n")


NETWORK_STATES = {
    "no_network": _no_network,
    "unusable_network": _unusable_network,
    "older_bibliography": _older_bibliography,
}


def change_the_corpus(root: Path) -> None:
    bib = root / "papers" / "bibliography.bib"
    text = bib.read_text(encoding="utf-8")
    assert SYNC_TITLE in text
    entries = text.split("\n@")
    kept = [entry for entry in entries if not entry.lstrip("@").startswith(f"article{{{INTEROP},")]
    assert len(kept) == len(entries) - 1
    changed = "\n@".join(kept).replace(SYNC_TITLE, "Pushing Twin State on Every Change")
    bib.write_text(changed, encoding="utf-8")
    done = run_cli(root, "corpus", "sync", "--remove-stale")
    assert done.returncode == 0, done.stderr


@contextlib.contextmanager
def lock_held_elsewhere(path: Path):
    context = multiprocessing.get_context("spawn")
    started = context.Event()
    holder = context.Process(target=hold, args=(str(path), started))
    holder.start()
    try:
        assert started.wait(HOLDER_TIMEOUT), holder.exitcode
        yield
    finally:
        holder.kill()
        holder.join(HOLDER_TIMEOUT)
