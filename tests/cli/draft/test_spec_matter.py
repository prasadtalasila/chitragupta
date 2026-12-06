from chitragupta.cli.draft import spec as spec_cli
from chitragupta.core.draft import spec


def test_init_writes_an_outline_with_the_matter_and_the_two_files_the_author_owns(
    book_dir, isolated_config, capsys
):
    assert (
        spec_cli.main(
            ["init", str(book_dir), "--title", "Composable Twins", "--author", "Jane Doe"]
        )
        == 0
    )
    parsed = spec.parse(spec.spec_path(book_dir).read_text(encoding="utf-8"))
    assert parsed["problems"] == []
    assert parsed["author"] == "Jane Doe"
    ids = [entry["id"] for entry in parsed["units"]]
    assert ids[:2] == ["front", "preface"]
    assert ids[-7:] == ["back", "glossary", "symbols", "figures", "tables", "solutions", "index"]

    preface = book_dir / "preface.md"
    copyright_page = spec.spec_dir(book_dir) / "copyright.tex"
    assert preface.read_text(encoding="utf-8").startswith("# Preface\n")
    assert "All rights reserved." in copyright_page.read_text(encoding="utf-8")
    out = capsys.readouterr().out
    assert f"Wrote {preface}: the preface is yours to write." in out
    assert f"Wrote {copyright_page}: the copyright page is yours to edit." in out
    index_toml = spec.spec_dir(book_dir) / "index.toml"
    assert "min_mentions = 2" in index_toml.read_text(encoding="utf-8")
    assert f"Wrote {index_toml}: the index's exceptions are yours to edit." in out


def test_init_without_an_author_writes_no_author_line(book_dir):
    spec_cli.main(["init", str(book_dir)])
    assert spec.parse(spec.spec_path(book_dir).read_text(encoding="utf-8"))["author"] is None


def test_init_never_overwrites_a_preface_or_copyright_page_already_there(book_dir, capsys):
    book_dir.mkdir(parents=True, exist_ok=True)
    (book_dir / "preface.md").write_text("# Preface\n\nMine.\n", encoding="utf-8")
    copyright_page = spec.spec_dir(book_dir) / "copyright.tex"
    copyright_page.parent.mkdir(parents=True, exist_ok=True)
    copyright_page.write_text("Mine.\n", encoding="utf-8")
    (copyright_page.parent / "index.toml").write_text("# mine\n", encoding="utf-8")
    assert spec_cli.main(["init", str(book_dir)]) == 0
    assert (copyright_page.parent / "index.toml").read_text(encoding="utf-8") == "# mine\n"
    assert (book_dir / "preface.md").read_text(encoding="utf-8") == "# Preface\n\nMine.\n"
    assert copyright_page.read_text(encoding="utf-8") == "Mine.\n"
    assert "yours to" not in capsys.readouterr().out


def test_the_first_sign_off_writes_the_year_and_later_ones_leave_it(book_dir, capsys, monkeypatch):
    from chitragupta.core.draft.spec import _scaffold

    spec_cli.main(["init", str(book_dir)])
    copyright_page = spec.spec_dir(book_dir) / "copyright.tex"
    assert "<year>" in copyright_page.read_text(encoding="utf-8")
    monkeypatch.setattr(_scaffold, "_this_year", lambda: 2026)
    capsys.readouterr()
    assert spec_cli.main(["sign", str(book_dir)]) == 0
    text = copyright_page.read_text(encoding="utf-8")
    assert "<year>" not in text and r"\copyright\ 2026 \BookAuthor" in text
    assert (
        f"Wrote the year 2026 into {copyright_page}; change it there by hand from now on."
        in capsys.readouterr().out
    )

    monkeypatch.setattr(_scaffold, "_this_year", lambda: 2027)
    spec_cli.main(["sign", str(book_dir)])
    assert copyright_page.read_text(encoding="utf-8") == text
    assert "Wrote the year" not in capsys.readouterr().out


def test_signing_a_book_with_no_copyright_page_creates_none(book_dir):
    spec_cli.main(["init", str(book_dir)])
    copyright_page = spec.spec_dir(book_dir) / "copyright.tex"
    copyright_page.unlink()
    assert spec_cli.main(["sign", str(book_dir)]) == 0
    assert not copyright_page.exists()


def test_show_prints_the_author_under_the_title(book_dir, capsys):
    spec_cli.main(["init", str(book_dir), "--title", "Composable Twins", "--author", "Jane Doe"])
    capsys.readouterr()
    spec_cli.main(["show", str(book_dir)])
    assert capsys.readouterr().out.startswith(
        "Composable Twins\n  author: Jane Doe\n  solutions: back-matter\n"
    )


def test_show_prints_a_stated_solutions_policy(book_dir, capsys):
    spec_cli.main(["init", str(book_dir), "--title", "Composable Twins"])
    path = spec.spec_path(book_dir)
    text = path.read_text(encoding="utf-8")
    text = text.replace("- solutions: back-matter", "- solutions: none")
    path.write_text(text.replace("### Solutions to selected exercises {#solutions}\n\n", ""))
    capsys.readouterr()
    spec_cli.main(["show", str(book_dir)])
    assert capsys.readouterr().out.startswith("Composable Twins\n  solutions: none\n")


def test_align_and_status_treat_a_generated_page_as_a_page(book_dir, capsys):
    spec_cli.main(["init", str(book_dir)])
    capsys.readouterr()
    spec_cli.main(["align", str(book_dir)])
    out = capsys.readouterr().out
    assert "preface" in out
    assert not [name for name in spec.GENERATED if f"  {name} " in out]
    spec_cli.main(["status", str(book_dir)])
    assert "3 parts, 2 chapters, 1 section, 6 generated pages" in capsys.readouterr().out
