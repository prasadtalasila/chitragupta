import pytest

from chitragupta.core import config, refusals
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import dossier, retrieve
from chitragupta.core.corpus.retrieval import spelling as retrieval_spelling

from tests.conftest import add_citable, reported
from tests.core.corpus.test_retrieval_passages import FILLER, paragraph, seeded
from tests.ledger_faults import damage_past_the_header


def shown(found):
    return [event["payload"] for event in found if event["kind"] == retrieve.SHOWN]


class TestBuildRetrieveSearch:
    def test_the_payload_holds_each_hit_and_what_it_cost(self, twin_patterns):
        payload = retrieve.build_retrieve_search("digital twin architecture")
        (hit,) = payload["results"]
        assert (hit["citekey"], hit["title"], hit["page"], hit["passage_index"]) == (
            "a2024",
            "Twin Patterns",
            None,
            None,
        )
        assert "architecture patterns" in hit["text"]
        assert payload["chars"] == len(hit["text"])
        assert payload["unit"] == retrieve.DOCUMENT
        assert (payload["logged"], payload["log_error"], payload["missing_parsed"]) == (
            None,
            None,
            0,
        )

    def test_the_shown_payload_is_emitted_before_the_log_is_written(
        self, twin_patterns, drafts_survey, emitted
    ):
        payload = retrieve.build_retrieve_search("digital twin", log=str(drafts_survey))
        (before,) = shown(emitted)
        assert set(payload) - set(before) == {"verb", "command", "version", "notes"}
        assert before == {
            **{key: payload[key] for key in before},
            "logged": None,
            "log_error": None,
        }
        assert payload["logged"] == str(dossier.dossier_dir(drafts_survey) / "retrieval.md")

    def test_a_failed_log_is_a_field_not_a_raise(self, twin_patterns, isolated_config, tmp_path):
        stray = tmp_path / "stray.md"
        payload = retrieve.build_retrieve_search("digital twin", log=str(stray))
        assert payload["logged"] is None
        assert str(stray) in payload["log_error"]

    def test_a_mistyped_draft_makes_no_dossier(self, twin_patterns, drafts_survey):
        typo = drafts_survey.with_name("survy.md")
        payload = retrieve.build_retrieve_search("digital twin", log=str(typo))
        assert payload["results"] and payload["logged"] is None
        assert "survy.md" in payload["log_error"]
        assert not dossier.dossier_dir(typo).exists()

    def test_a_dossier_made_before_its_draft_is_logged_to(self, twin_patterns, drafts_survey):
        later = drafts_survey.with_name("later.md")
        dossier.dossier_dir(later).mkdir(parents=True)
        payload = retrieve.build_retrieve_search("digital twin", log=str(later))
        assert payload["logged"] == str(dossier.dossier_dir(later) / "retrieval.md")

    def test_the_missing_parsed_count_is_returned_with_the_hits(self, twin_patterns):
        add_citable(twin_patterns, "b2024", title="Twin Gone")
        for y_prev in (None, "earlier prose about twins"):
            payload = retrieve.build_retrieve_search("digital twin", y_prev=y_prev)
            assert payload["missing_parsed"] == 1

    def test_a_long_y_prev_is_marked_cut(self, twin_patterns):
        payload = retrieve.build_retrieve_search("digital twin", y_prev="digital twin " * 300)
        assert payload["y_prev_truncated"] is True

    def test_the_notes_come_first_and_as_notes(self, twin_patterns, emitted):
        retrieve.build_retrieve_search("x digital twin")
        assert emitted[0]["kind"] == "notice"
        assert "too short to search on (dropped): x" in reported(emitted, "note")
        assert emitted[-1]["kind"] == retrieve.SHOWN

    def test_the_passage_unit_reports_its_page_and_unreachable_sources(self, ledger_con):
        seeded(ledger_con, "a2024", [paragraph(f"greenhouse humidity {FILLER}", page=7)])
        add_citable(ledger_con, "b2024", title="Greenhouse Humidity")
        payload = retrieve.build_retrieve_search("greenhouse humidity", unit=retrieve.PASSAGE)
        (hit,) = payload["results"]
        assert (hit["page"], hit["passage_index"], payload["without_sidecar"]) == (7, 0, 1)

    def test_a_collection_is_resolved_to_the_slug_it_names(self, collection_corpus):
        payload = retrieve.build_retrieve_search("modelling", collection="digital-twins")
        assert payload["collection"] == "digital-twins"
        assert [hit["citekey"] for hit in payload["results"]] == ["in_sub_2024"]


class TestTerms:
    def test_a_plain_query_names_its_typed_words(self, twin_patterns):
        payload = retrieve.build_retrieve_search("What is a digital twin architecture?")
        assert payload["terms"] == ["digital", "twin", "architecture"]
        assert list(payload)[3:5] == ["query", "terms"]

    def test_an_acronym_adds_the_words_it_stands_for(self, acronym_corpus):
        payload = retrieve.build_retrieve_search("DT calibrated")
        assert payload["terms"] == ["dt", "calibrated", "digital", "twin"]

    def test_a_correction_adds_the_corpus_spelling(self, twin_patterns, monkeypatch):
        monkeypatch.setattr(config, "SPELLING_CORRECTION", True)
        monkeypatch.setattr(
            retrieval_spelling, "vocabulary", lambda _tokenize_item: {"architecture": 5, "x": 1}
        )
        payload = retrieve.build_retrieve_search("architecutre")
        assert payload["terms"] == ["architecutre", "architecture"]

    def test_a_stopwords_only_query_has_no_terms(self, twin_patterns, emitted):
        payload = retrieve.build_retrieve_search("x of the")
        assert (payload["terms"], payload["results"]) == ([], [])
        assert "too short to search on (dropped): x" in reported(emitted, "note")

    def test_the_passage_unit_names_the_same_terms(self, ledger_con):
        seeded(ledger_con, "a2024", [paragraph(f"greenhouse humidity {FILLER}", page=7)])
        payload = retrieve.build_retrieve_search("the greenhouse humidity", unit=retrieve.PASSAGE)
        assert payload["terms"] == ["greenhouse", "humidity"]

    def test_y_prev_adds_no_term(self, twin_patterns):
        payload = retrieve.build_retrieve_search("digital twin", y_prev="architecture patterns")
        assert payload["terms"] == ["digital", "twin"]


class TestRefusals:
    def test_no_ledger_is_refused_before_any_note(self, isolated_config, emitted):
        with pytest.raises(ledger.NoLedger):
            retrieve.build_retrieve_search("x y")
        assert emitted == []

    def test_y_prev_with_passages_exits_1_after_the_notes(self, twin_patterns, emitted):
        with pytest.raises(retrieve.YPrevRefused) as caught:
            retrieve.build_retrieve_search("x", unit=retrieve.PASSAGE, y_prev="prose")
        assert caught.value.exit_code == 1
        assert isinstance(caught.value, refusals.UsageRefused)
        assert "too short" in reported(emitted, "note")
        assert shown(emitted) == []

    def test_an_unknown_collection_exits_2(self, collection_corpus):
        with pytest.raises(refusals.UsageRefused) as caught:
            retrieve.build_retrieve_search("modelling", collection="nonexistent")
        assert caught.value.exit_code == 2
        assert str(caught.value).startswith("no collection 'nonexistent'")

    @pytest.mark.parametrize("unit", [retrieve.DOCUMENT, retrieve.PASSAGE])
    def test_damage_past_the_header_is_the_unreadable_refusal_exiting_3(self, twin_patterns, unit):
        damage_past_the_header(config.LEDGER_PATH)
        with pytest.raises(ledger.UnreadableLedger) as caught:
            retrieve.build_retrieve_search("digital twin", unit=unit)
        assert caught.value.exit_code == ledger.EXIT_UNREADABLE == 3
        assert str(caught.value).startswith(
            f"The ledger at {config.LEDGER_PATH} exists but could not be read: "
        )

    def test_a_file_that_is_no_database_exits_3_as_corpus_ledger_does(self, twin_patterns):
        config.LEDGER_PATH.write_bytes(b"not a database, just bytes" * 40)
        with pytest.raises(ledger.UnreadableLedger) as caught:
            retrieve.build_retrieve_search("digital twin")
        assert caught.value.exit_code == 3

    @pytest.mark.parametrize(
        "damage",
        [
            lambda path: path.write_bytes(b"not a database, just bytes" * 40),
            damage_past_the_header,
        ],
        ids=["no-database", "damaged-page"],
    )
    def test_evidence_exits_3_on_an_unreadable_ledger_as_search_does(self, twin_patterns, damage):
        damage(config.LEDGER_PATH)
        with pytest.raises(ledger.UnreadableLedger) as caught:
            retrieve.build_retrieve_evidence("digital twin", citekey="a2024")
        assert caught.value.exit_code == ledger.EXIT_UNREADABLE

    def test_an_unknown_citekey_is_named_without_quotes(self, twin_patterns, emitted):
        with pytest.raises(refusals.NotFound) as caught:
            retrieve.build_retrieve_evidence("digital twin", citekey="b2024")
        assert str(caught.value) == "b2024 is not in the ledger"
        assert shown(emitted) == []


class TestBuildRetrieveEvidence:
    def test_the_payload_holds_the_passages(self, twin_patterns, drafts_survey):
        payload = retrieve.build_retrieve_evidence(
            "architecture patterns", citekey="a2024", log=str(drafts_survey)
        )
        assert payload["citekey"] == "a2024"
        assert payload["passages"] and payload["chars"] == sum(map(len, payload["passages"]))
        assert payload["logged"] == str(dossier.dossier_dir(drafts_survey) / "retrieval.md")

    def test_no_matching_passage_is_an_empty_list(self, twin_patterns):
        payload = retrieve.build_retrieve_evidence("quantum chromodynamics", citekey="a2024")
        assert (payload["passages"], payload["chars"]) == ([], 0)


def _figure_index(citekey="a2024"):
    import json

    config.DOCLING_DIR.mkdir(parents=True, exist_ok=True)
    (config.DOCLING_DIR / f"{citekey}.figures.json").write_text(
        json.dumps(
            [
                {"page": 7, "caption": "Figure 3. Layers", "cite": "Figure 3 of [@a2024], p.7"},
                {"page": 8, "caption": "Fig. 9. Loop", "cite": "Figure 9 of [@a2024], p.8"},
            ]
        ),
        encoding="utf-8",
    )


@pytest.fixture
def figured_patterns(ledger_con):
    from tests.conftest import parsed_file

    parsed = parsed_file("a2024")
    parsed.write_text(
        "padding " * 50 + "digital twin architecture patterns catalog, see Figure 3 and Fig. 4",
        encoding="utf-8",
    )
    add_citable(ledger_con, "a2024", title="Twin Patterns")
    ledger.mark_parsed(ledger_con, "a2024", parsed)
    return ledger_con


class TestFigureReferences:
    def test_evidence_payload_has_figures_per_window(self, figured_patterns):
        _figure_index()
        payload = retrieve.build_retrieve_evidence("architecture patterns", citekey="a2024")
        assert len(payload["passage_figures"]) == len(payload["passages"]) == 1
        assert payload["passage_figures"][0] == {
            "status": "indexed",
            "cites": ["Figure 3 of [@a2024], p.7"],
            "unresolved": ["Fig. 4"],
        }

    def test_evidence_without_an_index_is_not_indexed(self, figured_patterns):
        payload = retrieve.build_retrieve_evidence("architecture patterns", citekey="a2024")
        assert payload["passage_figures"][0]["status"] == "not_indexed"

    def test_passage_hit_figures_and_next_paragraph(self, ledger_con):
        seeded(
            ledger_con,
            "a2024",
            [
                paragraph(f"greenhouse humidity as in Fig. 3 {FILLER}", page=7),
                paragraph(f"the loop of Figure 9 and Figure 3 {FILLER}", page=8),
            ],
        )
        _figure_index()
        payload = retrieve.build_retrieve_search("greenhouse humidity", unit=retrieve.PASSAGE)
        (hit,) = payload["results"]
        assert hit["figures"]["cites"] == ["Figure 3 of [@a2024], p.7"]
        assert hit["figures_next"] == ["Figure 9 of [@a2024], p.8"]

    def test_last_passage_has_no_next_paragraph(self, ledger_con):
        seeded(ledger_con, "a2024", [paragraph(f"greenhouse humidity {FILLER}", page=7)])
        _figure_index()
        payload = retrieve.build_retrieve_search("greenhouse humidity", unit=retrieve.PASSAGE)
        (hit,) = payload["results"]
        assert (hit["figures"]["cites"], hit["figures_next"]) == ([], [])

    def test_document_unit_hit_resolves_its_snippet(self, figured_patterns):
        _figure_index()
        payload = retrieve.build_retrieve_search("architecture patterns catalog")
        (hit,) = payload["results"]
        assert hit["figures"]["cites"] == ["Figure 3 of [@a2024], p.7"]
        assert hit["figures_next"] == []
