import hashlib
import re
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from tests.conftest import REPO_ROOT

BASH = shutil.which("bash")
SCRIPT = (REPO_ROOT / "scripts" / "install_full_pipeline.sh").read_text(encoding="utf-8")
FONT = b"not really a font"
NAME = "STIXTwoText-Regular.otf"

pytestmark = pytest.mark.skipif(
    BASH is None or shutil.which("curl") is None or sys.platform == "win32",
    reason="runs the POSIX install script's STIX Two function in bash, with curl",
)


def _function(name: str) -> str:
    return re.search(rf"{name}\(\) \{{.*?\n\}}\n", SCRIPT, re.S).group(0)


class Flaky(BaseHTTPRequestHandler):
    unavailable = 0
    asked: list = []

    def do_GET(self):
        Flaky.asked.append(self.path)
        if len(Flaky.asked) <= Flaky.unavailable:
            self.send_response(503)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Length", str(len(FONT)))
        self.end_headers()
        self.wfile.write(FONT)

    def log_message(self, *_args):
        pass


@pytest.fixture
def served():
    Flaky.asked = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), Flaky)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()


def _install(tmp_path, server):
    base = f"http://127.0.0.1:{server.server_address[1]}"
    function = re.sub(r'stix_base="[^"]+"', f'stix_base="{base}"', _function("install_stix_two"))
    snippet = (
        f'STIX_TWO_FILES=("{NAME}:{hashlib.sha256(FONT).hexdigest()}")\n'
        f'STIX_TWO_DIR="{tmp_path / "fonts"}"\n'
        'sudo_if_needed() { "$@"; }\n' + function + "install_stix_two"
    )
    return subprocess.run(
        [BASH, "-c", snippet], capture_output=True, text=True, timeout=60, check=False
    )


def test_a_font_download_the_server_refuses_once_is_fetched_on_a_retry(tmp_path, served):
    Flaky.unavailable = 1
    result = _install(tmp_path, served)
    assert result.returncode == 0, result.stderr
    assert "could not download" not in result.stderr
    assert (tmp_path / "fonts" / NAME).read_bytes() == FONT
    assert len(Flaky.asked) == 2


def test_a_font_download_the_server_keeps_refusing_warns_and_installs_nothing(tmp_path, served):
    Flaky.unavailable = 100
    result = _install(tmp_path, served)
    assert result.returncode == 0
    assert "could not download STIX Two" in result.stderr
    assert not (tmp_path / "fonts").exists()
    assert len(Flaky.asked) == 4
