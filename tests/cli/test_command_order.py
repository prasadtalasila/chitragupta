import pytest

from chitragupta.cli import main as entry

ORDER = {
    "chitragupta": [
        "corpus",
        "draft",
        "review",
        "profile",
        "enrich",
        "config",
        "init",
        "doctor",
        "install",
        "figure",
        "webapp",
    ],
    "corpus": ["sync", "ledger", "topics", "discover", "citations", "pdf"],
    "draft": [
        "gate",
        "dossier",
        "retrieve",
        "references",
        "evidence",
        "render",
        "style",
        "spec",
        "unit",
        "registry",
        "book",
        "tldr",
        "style-notes",
        "figures",
        "paper",
        "diff",
        "tokens",
        "carry",
        "query",
        "actions",
        "preferences",
    ],
    "review": [
        "provenance",
        "verbatim",
        "coverage",
        "synthesis",
        "figure",
        "uncited",
        "quotation",
        "agenda",
        "support",
        "union",
        "digest",
        "authorship",
        "reader",
        "activity",
        "results",
        "sources",
        "candidates",
        "uncited-cards",
        "verbatim-cards",
        "feedback",
    ],
    "profile": ["card"],
    "figure": ["list", "sync", "new", "look", "check"],
    "config": ["list", "get", "set", "wizard"],
}


def _commands_block(argv, monkeypatch, capsys):
    monkeypatch.setenv("COLUMNS", "200")
    monkeypatch.setattr("sys.argv", ["chitragupta"])
    with pytest.raises(SystemExit) as excinfo:
        entry.main([*argv, "--help"])
    assert excinfo.value.code == 0
    out = capsys.readouterr().out
    return out.split("\nCommands:\n", 1)[1].split("\n\n", 1)[0].splitlines()


def test_the_top_level_tree_lists_commands_and_verbs_in_order(monkeypatch, capsys):
    tree = {}
    for line in _commands_block([], monkeypatch, capsys):
        name = line.split()[0]
        if line.startswith("    "):
            tree[next(reversed(tree))].append(name)
        else:
            tree[name] = []
    assert list(tree) == ORDER["chitragupta"]
    assert {name: verbs for name, verbs in tree.items() if verbs} == {
        name: verbs for name, verbs in ORDER.items() if name != "chitragupta"
    }


@pytest.mark.parametrize("layer", sorted(set(ORDER) - {"chitragupta"}))
def test_each_layer_lists_its_verbs_in_order(layer, monkeypatch, capsys):
    rows = _commands_block([layer], monkeypatch, capsys)
    assert [line.split()[0] for line in rows] == ORDER[layer]
