import sys
import types

import pytest

from chitragupta.core import config
from chitragupta.core.review import entailment
from chitragupta.core.corpus.discover import _resolve
from chitragupta.core.review import claim_support
from chitragupta.core.refusals import ToolMissing

ABSENT = {
    "ImportError": ImportError("No module named 'sentence_transformers'"),
    "RuntimeError": RuntimeError("[enrich].rerank_model could not be loaded"),
    "OSError": OSError("We couldn't connect to 'https://huggingface.co'"),
}


def _raising(failure):
    def load():
        raise failure

    return load


class TestTheEntailmentAid:
    def _cross_encoder(self, monkeypatch, failure):
        def construct(_model_id):
            raise failure

        module = types.ModuleType("sentence_transformers")
        module.CrossEncoder = construct
        monkeypatch.setitem(sys.modules, "sentence_transformers", module)

    @pytest.mark.parametrize(
        "failure", [ABSENT["RuntimeError"], ABSENT["OSError"]], ids=["RuntimeError", "OSError"]
    )
    def test_a_model_that_will_not_load_is_a_reason_not_a_traceback(self, monkeypatch, failure):
        self._cross_encoder(monkeypatch, failure)
        with pytest.raises(entailment.EntailmentUnavailable) as raised:
            entailment.Entailer().model  # pylint: disable=expression-not-assigned
        assert config.ENTAILMENT_MODEL in str(raised.value)
        assert str(failure) in str(raised.value)

    def test_the_aid_reports_not_run_and_exits_zero(self, isolated_config, monkeypatch):
        draft = isolated_config.DRAFTS_DIR / "t" / "d.md"
        draft.parent.mkdir(parents=True)
        draft.write_text("A claim [@p1].\n", encoding="utf-8")
        monkeypatch.setattr(entailment, "open_entailer", lambda: (entailment.Entailer(), None))

        def unavailable(*_args):
            raise entailment.EntailmentUnavailable("the entailment model 'm' could not be loaded")

        monkeypatch.setattr(claim_support, "build_report", unavailable)
        with pytest.raises(ToolMissing) as raised:
            claim_support.build_support(draft)
        assert raised.value.exit_code == 0
        assert str(raised.value).startswith("the entailment model 'm'")

    def test_without_the_extra_it_is_still_the_install_hint(self, monkeypatch):
        monkeypatch.setattr(entailment, "optional_stack", lambda: None)
        entailer, reason = entailment.open_entailer()
        assert entailer is None
        assert "enrich" in reason


class TestTheNoteIsOneLine:
    def test_only_the_first_line_of_the_failure_is_kept(self):
        _model, note = _resolve.optional_model(
            _raising(OSError("We couldn't connect.\nCheck your internet connection.")), "tier"
        )
        assert note == "tier unavailable (the model would not load: We couldn't connect.)"

    def test_a_failure_with_no_message_is_named_by_its_type(self):
        _model, note = _resolve.optional_model(_raising(OSError()), "tier")
        assert note == "tier unavailable (the model would not load: OSError)"

    def test_the_entailment_reason_is_trimmed_the_same_way(self, monkeypatch):
        for failure, shown in ((OSError("first\nsecond"), "(first)"), (OSError(), "(OSError)")):
            TestTheEntailmentAid()._cross_encoder(monkeypatch, failure)
            with pytest.raises(entailment.EntailmentUnavailable) as raised:
                entailment.Entailer().model  # pylint: disable=expression-not-assigned
            assert shown in str(raised.value)
            assert "second" not in str(raised.value)
