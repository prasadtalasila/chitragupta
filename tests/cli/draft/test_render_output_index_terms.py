import pytest

from chitragupta.cli.draft.render import main


def test_the_cli_refuses_index_terms_without_fragment(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        main([str(tmp_path / "ch.md"), "--format", "tex", "--index-terms", "t.json"])
    assert exc.value.code == 2
    assert "--index-terms needs --fragment" in capsys.readouterr().err
