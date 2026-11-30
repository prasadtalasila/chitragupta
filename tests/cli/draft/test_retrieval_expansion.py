import pytest

from chitragupta.cli.draft import retrieve


class TestAnUnreadableVocabularyIsSkipped:
    @pytest.mark.parametrize(
        "argv",
        [
            ["search", "DT fidelity"],
            ["search", "DT fidelity", "--unit", "passage"],
            ["evidence", "DT fidelity", "--citekey", "a2024"],
        ],
        ids=["search", "passage-search", "evidence"],
    )
    def test_every_consumer_exits_zero_with_one_note(self, malformed_acronyms, capsys, argv):
        assert retrieve.main(argv) == 0
        err = capsys.readouterr().err
        assert err.count("acronym file skipped") == 1
        assert str(malformed_acronyms) in err
