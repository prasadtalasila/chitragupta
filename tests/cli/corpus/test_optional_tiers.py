import pytest

from chitragupta.cli.corpus import discover
from chitragupta.core import config
from chitragupta.core.corpus.discover import _overview, _resolve

from tests.core.corpus.test_discover import FakeModel, IndifferentReranker, prepare
from tests.core.corpus.test_optional_tiers import ABSENT, _raising

PHRASE = "simulation twin"


def _place(monkeypatch) -> None:
    FakeModel.VECTORS = {PHRASE: [1.0, 0.0]}
    monkeypatch.setattr(_resolve, "_load_model", lambda: FakeModel())


@pytest.fixture
def topics(isolated_config):
    prepare(isolated_config)
    return isolated_config


class TestTheSemanticRung:
    @pytest.mark.parametrize("failure", ABSENT.values(), ids=ABSENT)
    def test_a_model_that_will_not_load_falls_back_to_vocabulary(
        self, topics, monkeypatch, capsys, failure
    ):
        monkeypatch.setattr(_resolve, "_load_model", _raising(failure))
        monkeypatch.setattr(_resolve, "_load_reranker", lambda: IndifferentReranker())
        monkeypatch.setattr(config, "RERANK", True)
        assert discover.main([PHRASE]) == 0
        out = capsys.readouterr().out
        assert "digital twin" in out
        assert "note: semantic resolution unavailable" in out


class TestTheRerankRung:
    def test_it_is_never_loaded_with_the_flag_off(self, topics, monkeypatch, capsys):
        _place(monkeypatch)

        def refuse():
            raise AssertionError("loaded the cross-encoder with [enrich].rerank = false")

        monkeypatch.setattr(_resolve, "_load_reranker", refuse)
        monkeypatch.setattr(config, "RERANK", False)
        assert discover.main([PHRASE]) == 0
        assert "rerank" not in capsys.readouterr().out

    @pytest.mark.parametrize("failure", ABSENT.values(), ids=ABSENT)
    def test_a_reranker_that_will_not_load_keeps_the_fused_order(
        self, topics, monkeypatch, capsys, failure
    ):
        _place(monkeypatch)
        monkeypatch.setattr(_resolve, "_load_reranker", _raising(failure))
        monkeypatch.setattr(config, "RERANK", True)
        assert discover.main([PHRASE]) == 0
        out = capsys.readouterr().out
        assert "digital twin" in out
        assert "note: reranking unavailable" in out

    def test_both_degraded_rungs_are_named(self, topics, monkeypatch, capsys):
        monkeypatch.setattr(_resolve, "_load_model", _raising(ABSENT["OSError"]))
        monkeypatch.setattr(_resolve, "_load_reranker", _raising(ABSENT["RuntimeError"]))
        monkeypatch.setattr(config, "RERANK", True)
        assert discover.main([PHRASE]) == 0
        out = capsys.readouterr().out
        assert "semantic resolution unavailable" in out
        assert "reranking unavailable" in out


class TestTheOverviewSnippets:
    @pytest.mark.parametrize("failure", ABSENT.values(), ids=ABSENT)
    def test_a_model_that_will_not_load_writes_the_overview_without_them(
        self, topics, monkeypatch, tmp_path, failure
    ):
        monkeypatch.setattr(_overview, "_load_model", _raising(failure))
        out = tmp_path / "overview.md"
        assert discover.main(["digital twin", "--out", str(out)]) == 0
        text = out.read_text(encoding="utf-8")
        assert "# digital twin" in text
        assert "snippet" in text.lower()
