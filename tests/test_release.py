import json
import subprocess
import sys
import zipfile

import pytest

from chitragupta.core import terminal_profile
import scripts.release as release


def make_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
    subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)

    (repo / "pyproject.toml").write_text(
        '[project]\nname = "x"\nversion = "9.9.9"\n'
        '[project.urls]\nRepository = "https://github.com/example-owner/example-repo"\n',
        encoding="utf-8",
    )
    (repo / "README.md").write_text(
        "hello\n"
        '<img src="docs/logo.svg" alt="logo">\n'
        "[See GENRE.md](docs/GENRE.md)\n"
        "[already absolute](https://example.com/elsewhere)\n"
        "[in-page anchor](#hello)\n",
        encoding="utf-8",
    )
    (repo / "chitragupta").mkdir()
    (repo / "chitragupta" / "foo.py").write_text("x = 1")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_foo.py").write_text("def test_x(): pass")
    (repo / "DEVELOPER.md").write_text("dev notes")
    (repo / ".github" / "workflows").mkdir(parents=True)
    (repo / ".github" / "workflows" / "ci.yml").write_text("name: ci")
    (repo / ".gitignore").write_text("content/parsed/\n")
    (repo / "sonar-project.properties").write_text("sonar.projectKey=x\n")
    (repo / "codecov.yml").write_text("codecov:\n  notify:\n    after_n_builds: 2\n")
    (repo / "coveragerc-windows.toml").write_text('[tool.coverage.run]\nsource = ["chitragupta"]\n')
    (repo / "AGENTS.md").write_text("agent guidance")
    (repo / "DEVELOPER-AGENTS.md").write_text("agent guidance for developing this repo")
    (repo / "SOUL.md").write_text("why this exists")
    (repo / ".claude" / "skills" / "survey-writer").mkdir(parents=True)
    (repo / ".claude" / "skills" / "survey-writer" / "SKILL.md").write_text("# survey")
    (repo / "bench").mkdir()
    (repo / "bench" / "bench_docling.py").write_text("x = 1")
    (repo / "content" / "drafts").mkdir(parents=True)
    (repo / "content" / "drafts" / "example-tutorial.md").write_text("# Example")
    (repo / "papers" / "pdfs").mkdir(parents=True)
    (repo / "papers" / "pdfs" / "manifest.json").write_text("{}")
    (repo / "docker").mkdir()
    (repo / "docker" / "Dockerfile").write_text("FROM scratch")
    (repo / "docker" / ".env.example").write_text("FOO=bar")
    (repo / "DOCKER.md").write_text("# Running with Docker")
    (repo / "DOCKER-DEVELOPER.md").write_text("# Docker build verification")

    subprocess.run(["git", "add", "-A", "-f"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=repo, check=True)
    return repo


@pytest.fixture
def repo(tmp_path, monkeypatch):
    repo_dir = make_repo(tmp_path)
    monkeypatch.setattr(release, "REPO_ROOT", repo_dir)
    monkeypatch.setattr(release, "build_frontend", lambda: None)
    return repo_dir


class TestGetVersion:
    def test_reads_the_project_version(self, repo):
        assert release.get_version() == "9.9.9"


class TestGetRepository:
    def test_reads_the_project_repository_url(self, repo):
        assert release.get_repository() == "https://github.com/example-owner/example-repo"


class TestRenderPypiReadme:
    def test_an_image_src_becomes_an_absolute_raw_url(self, repo):
        rendered = release.render_pypi_readme("9.9.9")
        assert (
            'src="https://raw.githubusercontent.com/example-owner/'
            'example-repo/v9.9.9/docs/logo.svg"'
        ) in rendered

    def test_a_relative_markdown_link_becomes_an_absolute_blob_url(self, repo):
        rendered = release.render_pypi_readme("9.9.9")
        assert (
            "[See GENRE.md](https://github.com/example-owner/example-repo/"
            "blob/v9.9.9/docs/GENRE.md)"
        ) in rendered

    def test_an_already_absolute_link_is_left_alone(self, repo):
        rendered = release.render_pypi_readme("9.9.9")
        assert "[already absolute](https://example.com/elsewhere)" in rendered

    def test_an_in_page_anchor_link_is_left_alone(self, repo):
        rendered = release.render_pypi_readme("9.9.9")
        assert "[in-page anchor](#hello)" in rendered

    def test_the_tag_is_pinned_to_the_given_version_not_main(self, repo):
        rendered = release.render_pypi_readme("1.2.3")
        assert "/blob/v1.2.3/" in rendered
        assert "/main/" not in rendered


class TestTrackedFiles:
    def test_excludes_tests_but_ships_developer_md(self, repo):
        paths = release.tracked_files()
        assert "README.md" in paths
        assert "chitragupta/foo.py" in paths
        assert "pyproject.toml" in paths
        assert not any(p.startswith("tests/") for p in paths)
        assert "DEVELOPER.md" in paths
        assert "docker/Dockerfile" in paths

    def test_excludes_a_developer_only_skill_but_ships_the_rest(self, repo):
        skill = repo / ".claude" / "skills" / "demo-recorder"
        (skill / "scripts").mkdir(parents=True)
        (skill / "SKILL.md").write_text("---\nname: x\nmetadata:\n  audience: developer\n---\n")
        (skill / "scripts" / "tour.sh").write_text("#!")
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "dev skill"], cwd=repo, check=True)
        paths = release.tracked_files()
        assert ".claude/skills/survey-writer/SKILL.md" in paths
        assert not any(p.startswith(".claude/skills/demo-recorder") for p in paths)

    def test_excludes_github_and_gitignore(self, repo):
        paths = release.tracked_files()
        assert not any(p.startswith(".github/") for p in paths)
        assert ".gitignore" not in paths

    def test_excludes_sonar_project_properties(self, repo):
        paths = release.tracked_files()
        assert "sonar-project.properties" not in paths

    def test_excludes_the_frontend_source(self, repo):
        (repo / "frontend" / "src").mkdir(parents=True)
        (repo / "frontend" / "src" / "main.ts").write_text("export {};")
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "frontend"], cwd=repo, check=True)
        paths = release.tracked_files()
        assert not any(p.startswith("frontend/") for p in paths)

    def test_excludes_codecov_yml(self, repo):
        paths = release.tracked_files()
        assert "codecov.yml" not in paths

    def test_excludes_coveragerc_windows_toml(self, repo):
        paths = release.tracked_files()
        assert "coveragerc-windows.toml" not in paths

    def test_excludes_the_pylintrc(self, repo):
        (repo / ".pylintrc").write_text("[MAIN]\n")
        subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "pylintrc"], cwd=repo, check=True)
        assert ".pylintrc" not in release.tracked_files()

    def test_ships_all_three_agent_guidance_files(self, repo):
        paths = release.tracked_files()
        assert "SOUL.md" in paths
        assert "AGENTS.md" in paths
        assert "DEVELOPER-AGENTS.md" in paths
        assert ".claude/skills/survey-writer/SKILL.md" in paths

    def test_excludes_bench(self, repo):
        paths = release.tracked_files()
        assert not any(p.startswith("bench/") for p in paths)

    def test_excludes_tracked_files_under_content_and_papers(self, repo):
        paths = release.tracked_files()
        assert not any(p.startswith("content/") for p in paths)
        assert not any(p.startswith("papers/") for p in paths)


class TestBuildRelease:
    def test_zip_contains_only_non_dev_files(self, repo):
        import zipfile

        zip_path, n_files = release.build_release()

        assert zip_path == repo / "release" / "chitragupta-9.9.9.zip"
        assert zip_path.exists()
        assert n_files == 12  # README.md, SOUL.md, AGENTS.md, DEVELOPER-AGENTS.md,

        with zipfile.ZipFile(zip_path) as zf:
            names = set(zf.namelist())
        assert "chitragupta-9.9.9/README.md" in names
        assert "chitragupta-9.9.9/chitragupta/foo.py" in names
        assert not any("tests/" in n for n in names)
        assert any(n.endswith("/DEVELOPER.md") for n in names)

    def test_zip_excludes_github_and_gitignore(self, repo):
        import zipfile

        zip_path, _ = release.build_release()

        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
        assert not any(".github/" in n for n in names)
        assert not any(n.endswith("/.gitignore") for n in names)
        assert any(n.endswith("/SOUL.md") for n in names)
        assert any(n.endswith("/AGENTS.md") for n in names)
        assert any(n.endswith("/DEVELOPER-AGENTS.md") for n in names)
        assert any("/.claude/skills/" in n for n in names)

    def test_zip_ships_content_and_papers_as_empty_directories(self, repo):
        import zipfile

        zip_path, _ = release.build_release()

        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
        assert "chitragupta-9.9.9/content/" in names
        assert "chitragupta-9.9.9/papers/" in names
        assert not any(
            n.startswith("chitragupta-9.9.9/content/") and n != "chitragupta-9.9.9/content/"
            for n in names
        )
        assert not any(
            n.startswith("chitragupta-9.9.9/papers/") and n != "chitragupta-9.9.9/papers/"
            for n in names
        )

        assert list((repo / "release").iterdir()) == [zip_path]

    def test_rerunning_overwrites_stale_archive(self, repo):
        release.build_release()
        zip_path, _ = release.build_release()
        assert zip_path.exists()

    def test_leftover_staging_dir_from_a_crashed_run_is_cleared(self, repo):
        stale_staging = repo / "release" / "chitragupta-9.9.9"
        stale_staging.mkdir(parents=True)
        (stale_staging / "leftover-from-a-crashed-run.txt").write_text("stale")

        zip_path, n_files = release.build_release()

        assert n_files == 12
        assert not stale_staging.exists()


def commit_profiled(repo):
    for rel in terminal_profile.PROFILED:
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text('{"hooks": {}}', encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-q", "-m", "profiled"], cwd=repo, check=True)


def zipped(zip_path, rel):
    with zipfile.ZipFile(zip_path) as zf:
        return zf.read(f"chitragupta-9.9.9/{rel}")


class TestTheReleaseCarriesTheTerminalPolicy:
    def test_release_zip_carries_the_profile(self, repo):
        commit_profiled(repo)
        zip_path, _ = release.build_release()
        settings = json.loads(zipped(zip_path, ".claude/settings.json"))
        command = settings["hooks"]["PreToolUse"][-1]["hooks"][0]["command"]
        assert command == terminal_profile.hook_command("claude", None, None)
        assert command.split()[0] in ("python", '"python"')
        for rel in terminal_profile.PROFILED:
            want = terminal_profile.merged(rel, {"hooks": {}}, None, None)
            assert json.loads(zipped(zip_path, rel)) == want, rel

    def test_release_zip_carries_the_plugin_and_its_argv(self, repo):
        zip_path, _ = release.build_release()
        for rel, data in terminal_profile.extra_files(None, None).items():
            assert zipped(zip_path, rel) == data, rel

    def test_a_repo_without_a_profiled_file_ships_none(self, repo):
        zip_path, _ = release.build_release()
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
        assert not any(n.endswith(terminal_profile.PROFILED) for n in names)

    def test_the_checkout_is_left_as_it_was(self, repo):
        commit_profiled(repo)
        release.build_release()
        for rel in terminal_profile.PROFILED:
            assert (repo / rel).read_text(encoding="utf-8") == '{"hooks": {}}'


class TestTheProfileComesFromThisCheckout:
    def test_a_bare_interpreter_finds_it_through_the_checkout(self, monkeypatch):
        monkeypatch.setattr(sys, "path", [p for p in sys.path if p != str(release.CHECKOUT)])
        assert release.checkout_module("terminal_profile") is terminal_profile
        assert sys.path[0] == str(release.CHECKOUT)


class TestBuildDockerRelease:
    def test_zip_contains_only_docker_and_the_docker_doc(self, repo):
        import zipfile

        zip_path, n_files = release.build_docker_release()

        assert zip_path == repo / "release" / "chitragupta-docker-9.9.9.zip"
        assert zip_path.exists()
        assert n_files == 3  # docker/Dockerfile, docker/.env.example, DOCKER.md

        with zipfile.ZipFile(zip_path) as zf:
            names = set(zf.namelist())
        assert "chitragupta-docker-9.9.9/docker/Dockerfile" in names
        assert "chitragupta-docker-9.9.9/docker/.env.example" in names
        assert "chitragupta-docker-9.9.9/DOCKER.md" in names

    def test_zip_excludes_docker_developer_md(self, repo):
        import zipfile

        zip_path, _ = release.build_docker_release()

        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
        assert not any(n.endswith("/DOCKER-DEVELOPER.md") for n in names)
        assert not any("README.md" in n for n in names)

    def test_rerunning_overwrites_stale_archive(self, repo):
        release.build_docker_release()
        zip_path, _ = release.build_docker_release()
        assert zip_path.exists()


class TestMain:
    def test_main_prints_archive_path_and_returns_zero(self, repo, capsys):
        rc = release.main()
        assert rc == 0
        out = capsys.readouterr().out
        assert "chitragupta-9.9.9.zip" in out
        assert "chitragupta-docker-9.9.9.zip" in out

    def test_main_also_writes_the_pypi_readme(self, repo, capsys):
        release.main()
        out = capsys.readouterr().out
        assert "README.pypi.md" in out
        rendered = (repo / "README.pypi.md").read_text(encoding="utf-8")
        assert "raw.githubusercontent.com" in rendered
