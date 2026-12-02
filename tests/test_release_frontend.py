import shutil
import subprocess
import zipfile

import pytest

import scripts.release as release
from tests.test_release import make_repo


@pytest.fixture
def repo(tmp_path, monkeypatch):
    repo_dir = make_repo(tmp_path)
    monkeypatch.setattr(release, "REPO_ROOT", repo_dir)
    return repo_dir


def _write_build(repo):
    app = repo / "assets" / "webapp" / "app"
    (app / "assets").mkdir(parents=True)
    (app / "index.html").write_text("<!doctype html>")
    (app / "assets" / "x.js").write_text("export {};")
    (app / "THIRD-PARTY-LICENSES.txt").write_text("vue")
    (app / ".vite").mkdir()
    (app / ".vite" / "manifest.json").write_text('{"index.html": {}}')


@pytest.fixture
def npm_calls(repo, monkeypatch):
    calls = []

    def fake_run(args, **kwargs):
        calls.append((args, kwargs))
        if args[-1] == "build":
            _write_build(repo)

    monkeypatch.setattr(release.subprocess, "run", fake_run)
    return calls


class TestBuildFrontend:
    def test_runs_npm_ci_then_the_build_from_the_repo_root(self, repo, npm_calls):
        release.build_frontend()
        assert [args for args, _ in npm_calls] == [
            ["npm", "--prefix", "frontend", "ci", "--ignore-scripts"],
            ["npm", "--prefix", "frontend", "run", "build"],
        ]
        assert all(kw == {"cwd": repo, "check": True} for _, kw in npm_calls)

    def test_leaves_the_build_manifest_out_of_what_ships(self, repo, npm_calls):
        release.build_frontend()
        app = repo / "assets" / "webapp" / "app"
        assert not (app / ".vite").exists()
        assert (app / "index.html").is_file()
        assert release.built_app_files() == [
            "assets/webapp/app/THIRD-PARTY-LICENSES.txt",
            "assets/webapp/app/assets/x.js",
            "assets/webapp/app/index.html",
        ]

    def test_refuses_when_the_build_wrote_no_index_html(self, repo, monkeypatch):
        monkeypatch.setattr(release.subprocess, "run", lambda args, **kwargs: None)
        with pytest.raises(SystemExit, match="assets/webapp/app/index.html"):
            release.build_frontend()


class TestBuildReleaseWithTheWebapp:
    def test_zip_contains_the_built_webapp_and_no_frontend(self, repo):
        (repo / ".gitignore").write_text("content/parsed/\nassets/webapp/app/\n")
        (repo / "frontend" / "src").mkdir(parents=True)
        (repo / "frontend" / "src" / "main.ts").write_text("export {};")
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "frontend"], cwd=repo, check=True)
        _write_build(repo)
        shutil.rmtree(repo / "assets" / "webapp" / "app" / ".vite")
        zip_path, n_files = release.build_release()
        with zipfile.ZipFile(zip_path) as zf:
            names = set(zf.namelist())
        prefix = "chitragupta-9.9.9/assets/webapp/app/"
        assert {
            prefix + "index.html",
            prefix + "assets/x.js",
            prefix + "THIRD-PARTY-LICENSES.txt",
        } <= names
        assert not any(n.startswith("chitragupta-9.9.9/frontend/") for n in names)
        assert n_files == 15


class TestMainBuildsTheFrontendFirst:
    def test_main_builds_the_webapp_before_zipping(self, repo, monkeypatch):
        order = []
        zipped = (repo / "release" / "r.zip", 0)
        monkeypatch.setattr(release, "build_frontend", lambda: order.append("frontend"))
        monkeypatch.setattr(release, "build_release", lambda: order.append("zip") or zipped)
        assert release.main() == 0
        assert order == ["frontend", "zip"]
