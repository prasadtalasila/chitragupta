"""The `Layout` the policy reads, for the webapp and the terminal hook."""

import os
from dataclasses import replace
from pathlib import Path

from chitragupta.core import config, webapp_runtime
from chitragupta.core.policy.actions import Layout


# The webapp's own OpenCode home, under the person's OpenCode data directory.
WEBAPP_OPENCODE = "chitragupta-webapp"


def _xdg(name: str, fallback: str) -> Path:
    value = os.environ.get(name)
    return Path(value) if value else Path.home() / fallback


def person_data() -> Path:
    return _xdg("XDG_DATA_HOME", ".local/share") / "opencode"


def person_config() -> Path:
    return _xdg("XDG_CONFIG_HOME", ".config") / "opencode"


def layout(
    root: Path,
    scope_dir: Path,
    codex_home: Path | None = None,
    *,
    opencode_home: Path | None = None,
) -> Layout:
    home = Path.home()
    named = os.environ.get("CODEX_HOME")
    dirs = (home / ".codex", *([Path(named)] if named else []))
    return Layout(
        root=root,
        content=config.CONTENT_DIR,
        papers=root / "papers",
        bib=config.BIB_FILE_PATH,
        ledger=config.LEDGER_PATH,
        scope_dir=scope_dir,
        drafts=config.DRAFTS_DIR,
        dossiers=config.DOSSIERS_DIR,
        rendered=config.RENDERED_DIR,
        review=config.REVIEW_DIR,
        runtime_dir=webapp_runtime.folder(root),
        codex_home=codex_home,
        home=home,
        codex_dirs=tuple(dict.fromkeys(dirs)),
        opencode_home=opencode_home,
        opencode_dirs=(person_data(), person_config()),
    )


def terminal_layout(root: Path) -> Layout:
    return replace(
        layout(root, webapp_runtime.folder(root)),
        reader_cards=config.READER_CARDS_DIR,
        sample_cards=config.SAMPLE_CARDS_DIR,
    )
