"""The token travels only in the URL fragment, which no server receives. The browser opens open.html
(0600) rather than the URL, so the token is never on a command line; server.json never holds it. No
runtime file goes under the project, where an agent could read it.
"""

import contextlib
import html
import json
import os
import secrets
import stat
import sys
import webbrowser
from collections.abc import Callable
from pathlib import Path

from chitragupta.core import webapp_runtime
from chitragupta.core._atomic_write import temp_sibling
from chitragupta.core.progname import prog_for_command

OPEN_FILE = webapp_runtime.OPEN_FILE
SERVER_FILE = webapp_runtime.SERVER_FILE
# Where an older version wrote every runtime file, the launch file included.
LEGACY_DIR = ".webapp"
EXIT_REFUSED = 2


def refuse(message: str, code: int = EXIT_REFUSED) -> int:
    """Says why neither server started."""
    print(f"{prog_for_command('webapp')}: {message}", file=sys.stderr)
    return code


def new_token() -> str:
    return secrets.token_urlsafe(32)


def launch_url(port: int, token: str) -> str:
    return f"http://127.0.0.1:{port}/#token={token}"


def runtime_dir(root: Path) -> Path:
    directory = webapp_runtime.folder(root)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(directory, 0o700)
    return directory


def private_lock(directory: Path) -> Path:
    """The lock and its holder file, created 0600 before sqlite opens them: both keep the mode they
    are created with.
    """
    for name in (webapp_runtime.LOCK_FILE, webapp_runtime.HOLDER_FILE):
        os.close(os.open(directory / name, os.O_WRONLY | os.O_CREAT, 0o600))
        os.chmod(directory / name, 0o600)
    return directory / webapp_runtime.LOCK_FILE


def remove_legacy_files(content: Path) -> None:
    """An older version's runtime files under `content/`, its token's launch file among them."""
    legacy = content / LEGACY_DIR
    # lstat, never stat: a symlinked folder or file is left, never followed.
    if not _is(legacy, stat.S_ISDIR):
        return
    for name in webapp_runtime.FILES:
        if _is(legacy / name, stat.S_ISREG):
            (legacy / name).unlink()
    with contextlib.suppress(OSError):
        legacy.rmdir()


def _is(path: Path, kind: Callable[[int], bool]) -> bool:
    try:
        return kind(path.lstat().st_mode)
    except OSError:
        return False


def write_private(path: Path, text: str) -> Path:
    # 0600 from the first byte, then moved into place whole.
    tmp = temp_sibling(path)
    try:
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(tmp, path)
    except OSError:
        tmp.unlink(missing_ok=True)
        raise
    return path


def write_open_file(directory: Path, url: str) -> Path:
    safe = html.escape(url, quote=True)
    page = (
        '<!doctype html>\n<meta charset="utf-8">\n'
        f'<meta http-equiv="refresh" content="0;url={safe}">\n'
        f'<p><a href="{safe}">Open the chitragupta webapp</a></p>\n'
    )
    return write_private(directory / OPEN_FILE, page)


def write_server_file(directory: Path, port: int, pid: int) -> Path:
    return write_private(directory / SERVER_FILE, json.dumps({"port": port, "pid": pid}))


def read_server_port(directory: Path) -> int | None:
    server = webapp_runtime.read_server(directory)
    return None if server is None else server["port"]


def remove_runtime_files(directory: Path) -> None:
    for name in (OPEN_FILE, SERVER_FILE):
        (directory / name).unlink(missing_ok=True)


def open_browser(page: Path, opener: Callable[[str], bool] = webbrowser.open) -> bool:
    return opener(page.as_uri())
