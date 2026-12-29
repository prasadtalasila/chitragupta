import pytest

from chitragupta.core import envelope


class TestEnvelope:
    def test_it_holds_the_verb_the_command_and_the_version_in_that_order(self):
        env = envelope.envelope("review agenda", "python -m chitragupta.review agenda d.md")
        assert list(env.items()) == [
            ("verb", "review agenda"),
            ("command", "python -m chitragupta.review agenda d.md"),
            ("version", envelope.version()),
        ]

    def test_two_calls_are_equal_and_carry_no_clock(self):
        first = envelope.envelope("doctor", "python -m chitragupta.doctor --json")
        second = envelope.envelope("doctor", "python -m chitragupta.doctor --json")
        assert first == second
        assert set(first) == {"verb", "command", "version"}


class TestEnveloped:
    def test_the_envelope_leads_and_the_payload_keeps_its_order(self):
        env = envelope.envelope("corpus ledger", "cmd")
        document = envelope.enveloped(env, {"view": "list", "rows": [], "count": 0})
        assert list(document) == ["verb", "command", "version", "view", "rows", "count"]

    @pytest.mark.parametrize("key", ["verb", "command", "version"])
    def test_a_payload_carrying_an_envelope_key_is_refused(self, key):
        env = envelope.envelope("corpus ledger", "cmd")
        with pytest.raises(ValueError, match=key):
            envelope.enveloped(env, {key: "mine"})
