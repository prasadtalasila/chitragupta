import inspect

import pytest

from chitragupta.core import envelope, events, results
from chitragupta.core.invocation import Invocation, Option, Positional

LEDGER = Invocation("corpus ledger", Positional("citekey"), Option("view", "--view"))
AGENDA = Invocation("review agenda", Positional("draft"))
RECHECK = Invocation("review verbatim recheck", Positional("draft"))
LOOK = Invocation("figure look")


@pytest.fixture
def registry(monkeypatch):
    fresh = {}
    monkeypatch.setattr(results, "REGISTRY", fresh)
    monkeypatch.setattr(results, "INVOCATIONS", {})
    return fresh


def _note(text):
    events.emit(events.Notice(kind="notice", channel="note", text=text))


def _report(text):
    events.emit(events.Notice(kind="notice", channel="report", text=text))


class TestAWrappedBuilder:
    def test_its_payload_gains_the_envelope_first_and_notes_last(self, registry):
        @results.command(LEDGER)
        def build_ledger(citekey, *, view="row"):
            return {"view": view, "citekey": citekey}

        document = build_ledger("smith_2024")
        assert list(document) == ["verb", "command", "version", "view", "citekey", "notes"]
        assert document["verb"] == "corpus ledger"
        assert document["command"] == (
            "python -m chitragupta.corpus ledger smith_2024 --view row --json"
        )
        assert document["version"] == envelope.version()
        assert document["notes"] == []

    def test_command_is_built_from_the_bound_arguments_defaults_included(self, registry):
        @results.command(LEDGER)
        def build_ledger(citekey, *, view="row"):
            return {"citekey": citekey}

        assert build_ledger(citekey="smith_2024")["command"].endswith(
            " ledger smith_2024 --view row --json"
        )

    def test_a_payload_carrying_an_envelope_key_is_refused(self, registry):
        @results.command(LEDGER)
        def build_ledger(citekey):
            return {"version": "mine"}

        with pytest.raises(ValueError, match="version"):
            build_ledger("smith_2024")

    def test_a_payload_carrying_notes_is_refused(self, registry):
        @results.command(LOOK)
        def build_figure_look():
            return {"notes": ["the payload's own"]}

        with pytest.raises(ValueError, match="notes"):
            build_figure_look()

    def test_it_is_registered_under_its_verb(self, registry):
        @results.command(LEDGER)
        def build_ledger(citekey):
            return {}

        @results.command(LEDGER)
        def build_ledger_rows(citekey):
            return {}

        assert registry == {"corpus ledger": [build_ledger, build_ledger_rows]}
        assert results.INVOCATIONS == {"corpus ledger": LEDGER}
        assert build_ledger.__wrapped__.__name__ == "build_ledger"

    def test_a_verb_given_a_second_invocation_is_refused(self, registry):
        @results.command(LEDGER)
        def build_ledger(citekey):
            return {}

        with pytest.raises(ValueError, match="corpus ledger"):
            results.command(Invocation("corpus ledger", Positional("citekey")))


class TestNotes:
    def test_each_note_is_collected_in_order_and_still_reaches_the_callers_sink(self, registry):
        @results.command(LEDGER)
        def build_ledger(citekey):
            _note("[note] one")
            _report("a report line")
            events.emit({"kind": "parsed", "citekey": citekey})
            _note("  WARNING: two")
            return {"citekey": citekey}

        seen = []
        with events.sink(seen.append):
            document = build_ledger("smith_2024")
        assert document["notes"] == ["[note] one", "  WARNING: two"]
        assert [event.get("text", event["kind"]) for event in seen] == [
            "[note] one",
            "a report line",
            "parsed",
            "  WARNING: two",
        ]

    def test_with_no_sink_the_notes_are_still_collected(self, registry):
        @results.command(LEDGER)
        def build_ledger(citekey):
            _note("only here")
            return {}

        assert build_ledger("smith_2024")["notes"] == ["only here"]

    def test_the_callers_sink_is_restored_afterwards(self, registry):
        @results.command(LEDGER)
        def build_ledger(citekey):
            return {}

        seen = []
        with events.sink(seen.append):
            build_ledger("smith_2024")
            assert events.current() == seen.append


class TestABuilderThatPlacesTheEnvelope:
    def test_it_is_handed_the_envelope_and_the_live_notes_and_keeps_its_order(self, registry):
        handed = {}

        @results.command(AGENDA)
        def build_agenda(draft, *, envelope, notes):
            _note("before filing")
            handed["filed"] = {**envelope, "draft": draft, "notes": list(notes)}
            _note("after filing")
            return {"aid": "agenda", **envelope, "draft": draft}

        document = build_agenda("d.md")
        assert list(document) == ["aid", "verb", "command", "version", "draft", "notes"]
        assert document["command"] == "python -m chitragupta.review agenda d.md --json"
        assert document["notes"] == ["before filing", "after filing"]
        assert handed["filed"]["notes"] == ["before filing"]

    def test_one_that_takes_only_the_envelope_gets_no_notes_argument(self, registry):
        @results.command(RECHECK)
        def build_verbatim_recheck(draft, *, envelope):
            return {**envelope, "draft": draft}

        assert build_verbatim_recheck("d.md")["notes"] == []

    def test_the_supplied_parameters_are_not_part_of_its_signature(self, registry):
        @results.command(AGENDA)
        def build_agenda(draft, *, accept=(), envelope, notes):
            return {**envelope}

        assert list(inspect.signature(build_agenda).parameters) == ["draft", "accept"]
        with pytest.raises(TypeError):
            build_agenda("d.md", envelope={})


class TestNoted:
    def test_notes_are_copied_last(self):
        notes = ["one"]
        document = results.noted({"a": 1}, notes)
        notes.append("two")
        assert document == {"a": 1, "notes": ["one"]}
        assert list(document)[-1] == "notes"
