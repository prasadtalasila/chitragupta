import io
import json

from chitragupta.cli.draft import spec as spec_cli
from chitragupta.core.draft import spec
from tests.kits.book import SPEC_TWO_CHAPTERS, write_spec

REWORDED = SPEC_TWO_CHAPTERS.replace("Composable Digital Twins", "Composable Twins")


def run(argv, monkeypatch, capsys, text=""):
    monkeypatch.setattr("sys.stdin", io.StringIO(text))
    capsys.readouterr()
    code = spec_cli.main(argv)
    return code, capsys.readouterr()


def test_write_takes_the_text_from_stdin_and_says_the_outline_is_not_signed(
    book_dir, monkeypatch, capsys
):
    write_spec(book_dir)
    code, seen = run(["write", str(book_dir)], monkeypatch, capsys, REWORDED)
    assert code == 0
    assert spec.spec_path(book_dir).read_text(encoding="utf-8") == REWORDED
    assert f"digest {spec.digest(REWORDED)}" in seen.out
    assert "not signed off" in seen.out


def test_write_over_a_signed_outline_prints_its_state_only(book_dir, monkeypatch, capsys):
    write_spec(book_dir, SPEC_TWO_CHAPTERS)
    spec_cli.main(["sign", str(book_dir)])
    code, seen = run(["write", str(book_dir), "--json"], monkeypatch, capsys, SPEC_TWO_CHAPTERS)
    assert code == 0 and json.loads(seen.out)["state"] == "signed"
    code, seen = run(["write", str(book_dir)], monkeypatch, capsys, SPEC_TWO_CHAPTERS)
    assert "signed, digest" in seen.out and "not signed off" not in seen.out


def test_write_refuses_text_that_does_not_parse_and_a_stale_base(book_dir, monkeypatch, capsys):
    write_spec(book_dir)
    code, seen = run(["write", str(book_dir)], monkeypatch, capsys, "# Book\n\n## Part I\n")
    assert code == 1 and "[spec]" in seen.err
    code, seen = run(["write", str(book_dir), "--base", "0" * 12], monkeypatch, capsys, REWORDED)
    assert code == 1 and "changed since it was read" in seen.err


def test_show_text_prints_the_outline_and_what_changed_since_it_was_signed(
    book_dir, monkeypatch, capsys
):
    write_spec(book_dir, SPEC_TWO_CHAPTERS)
    spec_cli.main(["sign", str(book_dir)])
    run(["write", str(book_dir)], monkeypatch, capsys, REWORDED)
    code, seen = run(["show", str(book_dir), "--text"], monkeypatch, capsys)
    assert code == 0
    assert seen.out.startswith(REWORDED)
    assert "Changed since it was signed:" in seen.out and "+# Composable Twins" in seen.out
    code, seen = run(["show", str(book_dir), "--text", "--unit", "ch-what"], monkeypatch, capsys)
    assert code == 2 and "not one unit" in seen.err


def test_show_text_of_an_unchanged_signed_outline_prints_no_diff(book_dir, monkeypatch, capsys):
    write_spec(book_dir, SPEC_TWO_CHAPTERS)
    spec_cli.main(["sign", str(book_dir)])
    code, seen = run(["show", str(book_dir), "--text"], monkeypatch, capsys)
    assert code == 0 and seen.out == SPEC_TWO_CHAPTERS


def test_show_text_of_an_outline_that_does_not_parse_lists_its_problems(
    book_dir, monkeypatch, capsys
):
    write_spec(book_dir, "# Book\n\n## Part I\n")
    code, seen = run(["show", str(book_dir), "--text"], monkeypatch, capsys)
    assert code == 0 and "Problems:" in seen.out and "[spec]" in seen.out
