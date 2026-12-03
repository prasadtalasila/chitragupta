from pathlib import PurePosixPath, PureWindowsPath

import pytest

from chitragupta.webapp.agent import _resume

ID = "01a23817-ed14-7e83-b7c1-1c1f44cd65e3"


def test_no_id_resumes_nothing():
    assert _resume.claude(None) is None
    assert _resume.codex(PurePosixPath("/home/user/.codex/x"), None) is None


def test_claude_resumes_by_id():
    assert _resume.claude(ID, windows=False) == f"claude --resume {ID}"
    assert _resume.claude(ID, windows=True) == f"claude --resume {ID}"


def test_codex_names_the_webapps_home_on_posix():
    home = PurePosixPath("/home/user/.codex/chitragupta-webapp/0123456789abcdef")
    assert _resume.codex(home, ID, windows=False) == f"CODEX_HOME={home} codex resume {ID}"


def test_a_home_with_a_space_is_quoted_on_posix():
    home = PurePosixPath("/home/a user/.codex/chitragupta-webapp/0123456789abcdef")
    assert _resume.codex(home, ID, windows=False) == f"CODEX_HOME='{home}' codex resume {ID}"


def test_codex_sets_the_home_in_powershell_on_windows():
    home = PureWindowsPath(r"C:\Users\o'neil\.codex\chitragupta-webapp\0123456789abcdef")
    found = _resume.codex(home, ID, windows=True)
    kept = r"C:\Users\o''neil\.codex\chitragupta-webapp\0123456789abcdef"
    assert found == f"$env:CODEX_HOME='{kept}'; codex resume {ID}"


@pytest.mark.parametrize("odd", ["a b", "x;rm -rf /", "it's"])
def test_an_odd_id_is_quoted_on_both(odd):
    assert _resume.claude(odd, windows=False).endswith(_resume.quote(odd, windows=False))
    assert _resume.quote(odd, windows=False) != odd
    assert _resume.quote(odd, windows=True) == "'" + odd.replace("'", "''") + "'"


def test_opencode_names_the_webapps_data_directory_on_posix():
    data = PurePosixPath("/home/a user/.local/share/opencode/chitragupta-webapp/data")
    found = _resume.opencode(data, ID, windows=False)
    assert found == f"XDG_DATA_HOME='{data}' opencode --session {ID}"
    assert _resume.opencode(data, None) is None


def test_opencode_sets_the_data_directory_in_powershell_on_windows():
    data = PureWindowsPath(r"C:\Users\o'neil\.local\share\opencode\chitragupta-webapp\data")
    found = _resume.opencode(data, ID, windows=True)
    kept = r"C:\Users\o''neil\.local\share\opencode\chitragupta-webapp\data"
    assert found == f"$env:XDG_DATA_HOME='{kept}'; opencode --session {ID}"
