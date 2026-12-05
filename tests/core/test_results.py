import functools
import inspect

import pytest

from chitragupta.core import envelope, events, results
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.refusals import NotFound, Refusal, UsageRefused

LEDGER = Invocation("corpus ledger", Positional("citekey"), Option("view", "--view"))
AGENDA = Invocation("review agenda", Positional("draft"))
RECHECK = Invocation("review verbatim recheck", Positional("draft"))
LOOK = Invocation("figure look")
SYNC = Invocation("corpus sync")


@pytest.fixture
def registry(monkeypatch):
    fresh = {}
    monkeypatch.setattr(results, "REGISTRY", fresh)
    monkeypatch.setattr(results, "INVOCATIONS", {})
    monkeypatch.setattr(results, "EVENTS", {})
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

    def test_an_event_union_is_registered_under_its_verb_only_when_given(self, registry):
        @results.command(SYNC, events=events.Notice | events.Interrupted)
        def build_sync():
            return {}

        @results.command(LEDGER)
        def build_ledger(citekey):
            return {}

        assert results.EVENTS == {"corpus sync": events.Notice | events.Interrupted}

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


class TestABuilderThatInstallsItsCallersSink:
    def test_the_notes_it_sends_through_on_event_are_collected_and_still_delivered(self, registry):
        @results.command(LOOK)
        def build_figure_look(*, on_event=events.ignore):
            with events.sink(on_event):
                _note("kept")
                _report("shown")
            return {}

        seen = []
        document = build_figure_look(on_event=seen.append)
        assert document["notes"] == ["kept"]
        assert [event["text"] for event in seen] == ["kept", "shown"]

    def test_its_default_sink_still_drops_every_event(self, registry, emitted):
        @results.command(LOOK)
        def build_figure_look(*, on_event=events.ignore):
            with events.sink(on_event):
                _note("kept")
            return {}

        assert build_figure_look()["notes"] == ["kept"]
        assert emitted == []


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


class TestARefusal:
    def test_raised_inside_a_builder_it_carries_the_envelope_and_the_notes_so_far(self, registry):
        @results.command(LEDGER)
        def build_ledger(citekey, *, view="row"):
            _note("[note] read nothing")
            raise NotFound(f"No such citekey: {citekey}")

        with pytest.raises(NotFound) as raised:
            build_ledger("smith_2024")
        assert raised.value.envelope == envelope.envelope(
            "corpus ledger", "python -m chitragupta.corpus ledger smith_2024 --view row --json"
        )
        assert raised.value.notes == ("[note] read nothing",)

    def test_its_document_is_the_envelope_the_refusal_and_the_notes(self, registry):
        @results.command(LEDGER)
        def build_ledger(citekey):
            _note("[note] one")
            raise UsageRefused("bad view", exit_code=1)

        with pytest.raises(UsageRefused) as raised:
            build_ledger("smith_2024")
        document = results.refusal_document(raised.value)
        assert list(document) == ["verb", "command", "version", "refusal", "notes"]
        assert document["refusal"] == {"reason": "usage", "message": "bad view", "exit_code": 1}
        assert document["notes"] == ["[note] one"]

    def test_a_subclass_reports_its_nearest_declared_reason(self, registry):
        class Planted(NotFound):
            pass

        @results.command(LEDGER)
        def build_ledger(citekey):
            raise Planted("gone")

        with pytest.raises(Planted) as raised:
            build_ledger("smith_2024")
        assert results.refusal_document(raised.value)["refusal"]["reason"] == "not_found"

    def test_one_raised_outside_a_builder_has_no_document(self):
        with pytest.raises(ValueError, match="outside a builder"):
            results.refusal_document(Refusal("never enveloped"))

    def test_the_envelope_of_a_run_is_known_before_it_runs(self, registry):
        @results.command(LEDGER)
        def build_ledger(citekey, *, view="row", on_event=events.ignore):
            return {}

        built = build_ledger("smith_2024", view="all")
        assert results.envelope_of(build_ledger, "smith_2024", view="all") == {
            key: built[key] for key in ("verb", "command", "version")
        }

    def test_one_raised_before_a_builder_ran_takes_the_envelope_it_would_have_had(self, registry):
        @results.command(LEDGER)
        def build_ledger(citekey, *, view="row"):
            return {}

        exc = results.refused(NotFound("gone"), build_ledger, "smith_2024", view="all")
        built = build_ledger("smith_2024", view="all")
        assert exc.envelope == {key: built[key] for key in ("verb", "command", "version")}
        assert exc.envelope["command"] == (
            "python -m chitragupta.corpus ledger smith_2024 --view all --json"
        )
        assert results.refusal_document(exc)["notes"] == []


def test_a_builder_is_slow_when_its_verbs_invocation_is_even_behind_a_wrapper(registry):
    @results.command(Invocation("draft render", slow=True))
    def build_render():
        return {}

    @results.command(LOOK)
    def build_look():
        return {}

    @functools.wraps(build_render)
    def wrapped():
        return build_render()

    assert results.slow(build_render) and results.slow(wrapped)
    assert not results.slow(build_look)
    assert not results.slow(lambda: None)


def test_printed_drops_the_keys_not_yet_printed():
    payload = {"verb": "v", "view": "x", "dossiers": []}
    assert results.printed(payload, ("view",)) == {"verb": "v", "dossiers": []}
    assert results.printed(payload, ()) is payload


class TestOnce:
    def test_outside_a_call_a_key_is_new_once_per_process(self):
        key = object()
        assert results.once(key)
        assert not results.once(key)

    def test_a_key_is_new_once_per_builder_call(self, registry):
        @results.command(LEDGER)
        def build_ledger(citekey):
            return {"seen": [results.once("a"), results.once("a"), results.once("b")]}

        assert build_ledger("x")["seen"] == [True, False, True]
        assert build_ledger("x")["seen"] == [True, False, True]

    def test_a_nested_builder_shares_its_callers_keys(self, registry):
        @results.command(AGENDA)
        def build_agenda(draft):
            return {"seen": [results.once("a")]}

        @results.command(LEDGER)
        def build_ledger(citekey):
            first = results.once("a")
            return {"seen": [first, *build_agenda("d")["seen"]]}

        assert build_ledger("x")["seen"] == [True, False]

    def test_a_call_scope_ends_with_its_block_and_nests_into_the_outer_one(self):
        with results.calling():
            assert results.once("a")
            with results.calling():
                assert not results.once("a")
            assert not results.once("a")
        key = object()
        assert results.once(key)

    def test_a_refused_call_still_ends_its_scope(self, registry):
        @results.command(LEDGER)
        def build_ledger(citekey):
            results.once("a")
            raise NotFound("gone")

        with pytest.raises(NotFound):
            build_ledger("x")
        assert results.once("a")
