import pytest

from chitragupta.cli.draft import evidence, gate, references, render, style
from chitragupta.core.corpus import ledger

from tests.cli._refusal import refusal_in
from tests.conftest import run_python
from tests.ledger_faults import damage_past_the_header

COMMANDS = [
    pytest.param(references, "references", [], id="references"),
    pytest.param(evidence, "evidence", [], id="evidence"),
    pytest.param(render, "render", ["--format", "tex"], id="render"),
    pytest.param(render, "render", ["--format", "tex", "--fragment"], id="render-fragment"),
    pytest.param(gate, "gate", [], id="gate"),
    pytest.param(style, "style", [], id="style"),
]


@pytest.fixture
def missing(isolated_config):
    return isolated_config.CONTENT_DIR / "drafts" / "no-such.md"


@pytest.fixture
def folder(isolated_config):
    drafts = isolated_config.CONTENT_DIR / "drafts"
    drafts.mkdir(parents=True, exist_ok=True)
    return drafts


def written(config):
    return sorted(config.CONTENT_DIR.rglob("*"))


@pytest.mark.parametrize("module, word, extra", COMMANDS)
class TestText:
    def test_a_missing_draft_is_one_stderr_line_exit_2(
        self, isolated_config, capsys, missing, module, word, extra
    ):
        assert module.main([str(missing), *extra]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == f"{word}: no such file: {missing}\n"
        assert not isolated_config.RENDERED_DIR.exists()

    def test_a_directory_is_one_stderr_line_exit_2(
        self, isolated_config, capsys, folder, module, word, extra
    ):
        before = written(isolated_config)
        assert module.main([str(folder), *extra]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == f"{word}: is a directory: {folder}\n"
        assert written(isolated_config) == before

    def test_a_missing_draft_wins_over_an_unreadable_ledger(
        self, isolated_config, capsys, missing, module, word, extra
    ):
        ledger.connect().close()
        damage_past_the_header(isolated_config.LEDGER_PATH)
        assert module.main([str(missing), *extra]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == f"{word}: no such file: {missing}\n"

    def test_a_missing_draft_outside_content_is_refused_as_missing(
        self, isolated_config, tmp_path, capsys, module, word, extra
    ):
        nowhere = tmp_path / "nowhere.md"
        assert module.main([str(nowhere), *extra]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == f"{word}: no such file: {nowhere}\n"


@pytest.mark.parametrize("module, word, extra", COMMANDS)
class TestJson:
    def test_a_missing_draft_is_a_not_found_document_exit_2(
        self, isolated_config, capsys, missing, module, word, extra
    ):
        assert module.main([str(missing), *extra, "--json"]) == 2
        captured = capsys.readouterr()
        document = refusal_in(captured.out, f"draft {word}", "not_found", 2)
        assert document["refusal"]["message"] == f"{word}: no such file: {missing}"
        assert document["notes"] == []
        assert captured.err == f"{word}: no such file: {missing}\n"

    def test_a_directory_is_a_not_found_document_exit_2(
        self, isolated_config, capsys, folder, module, word, extra
    ):
        assert module.main([str(folder), *extra, "--json"]) == 2
        captured = capsys.readouterr()
        document = refusal_in(captured.out, f"draft {word}", "not_found", 2)
        assert document["refusal"]["message"] == f"{word}: is a directory: {folder}"
        assert captured.err == f"{word}: is a directory: {folder}\n"

    def test_a_missing_draft_wins_over_an_unreadable_ledger(
        self, isolated_config, capsys, missing, module, word, extra
    ):
        ledger.connect().close()
        damage_past_the_header(isolated_config.LEDGER_PATH)
        assert module.main([str(missing), *extra, "--json"]) == 2
        refusal_in(capsys.readouterr().out, f"draft {word}", "not_found", 2)


class TestTheGate:
    def test_a_directory_among_drafts_checks_nothing(self, isolated_config, capsys, folder):
        good = folder / "good.md"
        good.write_text("No citations.\n", encoding="utf-8")
        missing = folder / "missing.md"

        assert gate.main([str(good), str(folder), str(missing)]) == 2

        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == f"gate: is a directory: {folder}\ngate: no such file: {missing}\n"


class TestStyle:
    def test_a_missing_draft_among_good_ones_checks_nothing(self, isolated_config, capsys, folder):
        good = folder / "good.md"
        good.write_text("Prose.\n", encoding="utf-8")
        missing = folder / "missing.md"

        assert style.main([str(good), str(missing)]) == 2

        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == f"style: no such file: {missing}\n"


@pytest.mark.parametrize("word", ["references", "evidence", "render", "gate", "style"])
def test_the_module_form_prints_no_traceback(isolated_config, missing, word):
    result = run_python("-m", "chitragupta.draft", word, str(missing), encoding="utf-8")
    assert result.returncode == 2
    assert result.stdout == ""
    assert result.stderr == f"{word}: no such file: {missing}\n"
