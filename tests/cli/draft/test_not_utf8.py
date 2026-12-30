import pytest

from chitragupta.cli.main import main
from chitragupta.core import events
from chitragupta.core.draft import dossier
from chitragupta.core.draft.carry import dossier_edits
from chitragupta.core.draft.dossier._outline_add import read_outline
from chitragupta.core.draft.dossier._stage import read_scope
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import MANUAL
from chitragupta.core.failures import explained

BINARY = b"\xff\xfe\x00"
D = "DRAFT"


@pytest.fixture
def draft(dossier_draft):
    dossier.init(dossier_draft, "survey")
    with events.sink(lambda _event: None):
        take(dossier_draft, trigger=MANUAL, label="one", with_dossier=True)
    return dossier_draft


def _named(capsys, path, argv):
    path.write_bytes(BINARY)
    code = main(["draft", *map(str, argv)])
    said = capsys.readouterr().err
    assert f"{path.name} is not UTF-8 text (byte 0xff at position 0)." in said
    assert code == 1


@pytest.mark.parametrize(
    "argv",
    [
        ["references", D],
        ["style", "fix", D, "x"],
        ["style", D],
        ["dossier", "snapshot", D, "--label", "two"],
        ["dossier", "mark-revision", D],
        ["dossier", "declare-author", D, "--author", "agents"],
        ["dossier", "rollback", D, "001"],
    ],
    ids=" ".join,
)
def test_a_command_names_the_draft_that_is_not_text(draft, capsys, argv):
    _named(capsys, draft, [draft if word == D else word for word in argv])


def test_carry_names_the_draft_that_is_not_text(draft, capsys):
    target = draft.with_name("other.md")
    target.write_text("# Other\n\n## 1. Start\n\ntext\n", encoding="utf-8")
    dossier.init(target, "survey")
    _named(capsys, draft, ["carry", draft, target, "--section", "1. First"])


@pytest.mark.parametrize(
    "argv", [["set-language", "en-GB"], ["stamp"], ["stage", "expanding"]], ids=lambda argv: argv[0]
)
def test_a_command_names_the_scope_that_is_not_text(draft, capsys, argv):
    _named(capsys, dossier.dossier_dir(draft) / "scope.md", ["dossier", argv[0], draft, *argv[1:]])


@pytest.mark.parametrize("read", [read_outline, dossier_edits.read, lambda p: read_scope(p.parent)])
def test_a_reader_that_keeps_line_ends_names_its_file(tmp_path, read):
    path = tmp_path / "scope.md"
    path.write_bytes(BINARY)
    with pytest.raises(UnicodeDecodeError) as raised:
        read(path)
    assert str(explained(raised.value)).startswith(f"{path} is not UTF-8 text")
