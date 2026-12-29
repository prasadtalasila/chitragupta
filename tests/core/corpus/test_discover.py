import json

import pytest

from chitragupta.core import config
from chitragupta.core.corpus.discover import (
    _data,
    _resolve,
    build_discover,
    discover_verdict,
)
from chitragupta.core.envelope import version
from chitragupta.core.refusals import NotFound, UsageRefused
from tests.substitutes import discover_models


def write_artefacts(cfg, graph=None, topic_set=None, topics=None):
    cfg.CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    if graph is not None:
        cfg.TOPIC_GRAPH_PATH.write_text(json.dumps(graph), encoding="utf-8")
    if topic_set is not None:
        cfg.TOPIC_SET_PATH.write_text(json.dumps(topic_set), encoding="utf-8")
    if topics is not None:
        cfg.TOPICS_PATH.write_text(json.dumps(topics), encoding="utf-8")


def make_ledger(cfg, citekeys):
    from chitragupta.core.corpus import ledger

    con = ledger.connect()
    for i, citekey in enumerate(citekeys):
        path = cfg.CONTENT_DIR / "parsed" / f"{citekey}.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"The opening sentence of {citekey} runs long enough to quote. "
            f"A second, longer sentence about the topic of {citekey} and its methods.",
            encoding="utf-8",
        )
        con.execute(
            "INSERT INTO items (citekey, item_type, title, year, status, parsed_path,"
            " last_synced, bib_fields) VALUES (?, 'article', ?, ?, 'parsed', ?, 't', ?)",
            (
                citekey,
                f"Title of {citekey}",
                str(2020 + i),
                str(path),
                json.dumps({"author": "Doe, Jane", "journal": "Journal of Tests"}),
            ),
        )
    con.commit()
    con.close()


GRAPH = {
    "model": "the-model",
    "n_docs": 4,
    "n_topics": 2,
    "corpus_mean": [0.5, 0.5],
    "topics": [
        {"label": "digital twin", "provenance": "seed", "size": 2, "centroid": [0.5, -0.5]},
        {"label": "machine learning", "provenance": "emergent", "size": 3, "centroid": [-0.5, 0.5]},
    ],
    "edges_overlap": [
        {
            "a": "digital twin",
            "b": "machine learning",
            "jaccard": 0.25,
            "overlap_coeff": 0.5,
            "p_value": 0.004,
            "shared": ["p2"],
        }
    ],
    "edges_semantic": [
        {"a": "digital twin", "b": "machine learning", "similarity": 0.61, "bridge": ["p2", "p3"]}
    ],
    "hierarchy": [],
}

TOPIC_SET = {
    "model": "the-model",
    "n_docs": 4,
    "topics": [
        {
            "label": "digital twin",
            "provenance": "seed",
            "topic_id": 0,
            "members": [{"citekey": "p1", "score": 0.9}, {"citekey": "p2", "score": 0.8}],
        },
        {
            "label": "machine learning",
            "provenance": "emergent",
            "topic_id": 1,
            "members": [
                {"citekey": "p2", "score": 0.7},
                {"citekey": "p3", "score": 0.6},
                {"citekey": "p4", "score": 0.5},
            ],
        },
    ],
    "uncovered": [],
}

TOPICS_JSON = {
    "topic_info": [
        {"Topic": 0, "Representation": ["twin", "simulation"]},
        {"Topic": 1, "Representation": ["learning", "models"]},
    ]
}


def prepare(cfg):
    write_artefacts(cfg, graph=GRAPH, topic_set=TOPIC_SET, topics=TOPICS_JSON)
    make_ledger(cfg, ["p1", "p2", "p3", "p4"])


class FakeModel:
    VECTORS: dict = {}

    def encode(self, texts, show_progress_bar=False):
        if isinstance(texts, str):
            return self.VECTORS[texts]
        return [self.VECTORS[t] for t in texts]


class IndifferentReranker:
    def predict(self, pairs):
        return [0.0] * len(pairs)


NOWHERE = [0.0, 0.0]


def place_nowhere(monkeypatch, phrase: str) -> None:
    FakeModel.VECTORS = {phrase: NOWHERE}
    discover_models(monkeypatch, embedder=lambda: FakeModel())


class TestResolveLadder:
    LABELS = ("digital twin", "machine learning")

    def test_exact_is_case_insensitive(self):
        assert _resolve.exact_match("Digital TWIN", self.LABELS) == "digital twin"

    def test_fuzzy_catches_a_typo(self):
        assert _resolve.fuzzy_match("digital twni", self.LABELS) == "digital twin"

    def test_fuzzy_refuses_a_distant_phrase(self):
        assert _resolve.fuzzy_match("quantum sensing", self.LABELS) is None

    def test_bm25_ranks_by_topic_vocabulary(self):
        vocab = {
            "digital twin": "digital twin twin simulation",
            "machine learning": "machine learning learning models",
        }
        ranked = _resolve.bm25_ranking("simulation of twins", vocab)
        assert ranked and ranked[0][0] == "digital twin"

    def test_rrf_rewards_agreement_between_rankings(self):
        fused = _resolve.rrf_fuse([["a", "b", "c"], ["b", "a", "c"]])
        labels = [label for label, _ in fused]
        assert set(labels[:2]) == {"a", "b"}
        assert labels[2] == "c"

    def test_resolution_records_the_rung_that_fired(self, isolated_config, monkeypatch):
        prepare(isolated_config)
        resolution = _resolve.resolve("digital twin", GRAPH, TOPIC_SET, {})
        assert resolution.via == "exact"
        assert resolution.label == "digital twin"

    def test_a_typo_resolves_through_the_fuzzy_rung(self, isolated_config):
        resolution = _resolve.resolve("digital twni", GRAPH, TOPIC_SET, {})
        assert resolution.via == "fuzzy"
        assert resolution.label == "digital twin"

    def test_a_topic_without_a_centroid_never_ranks_semantically(
        self, isolated_config, monkeypatch
    ):
        FakeModel.VECTORS = {"anything": [1.0, 0.0]}
        graph = dict(GRAPH)
        graph["topics"] = [
            {"label": "digital twin", "provenance": "seed", "size": 2, "centroid": [0.5, -0.5]},
            {"label": "unparsed", "provenance": "seed", "size": 1, "centroid": []},
        ]
        ranked = _resolve.semantic_ranking("anything", graph, FakeModel())
        assert [label for label, _ in ranked] == ["digital twin"]

    def test_hybrid_fires_when_lexical_rungs_miss(self, isolated_config, monkeypatch):
        FakeModel.VECTORS = {"cyber replica": [1.0, 0.0]}
        discover_models(
            monkeypatch, embedder=lambda: FakeModel(), cross_encoder=lambda: IndifferentReranker()
        )
        resolution = _resolve.resolve("cyber replica", GRAPH, TOPIC_SET, {}, min_similarity=0.2)
        assert resolution.via == "hybrid"
        assert resolution.label == "digital twin"

    def test_below_the_floor_falls_through_to_search(self, isolated_config, monkeypatch):
        FakeModel.VECTORS = {"unrelated phrase": [0.5, 0.5]}
        discover_models(monkeypatch, embedder=lambda: FakeModel())
        resolution = _resolve.resolve("unrelated phrase", GRAPH, TOPIC_SET, {}, min_similarity=0.9)
        assert resolution.label is None
        assert resolution.via == "search"

    def test_without_the_enrich_extra_it_degrades_and_says_so(self, isolated_config, monkeypatch):
        def refuse():
            raise ImportError("no sentence_transformers")

        discover_models(monkeypatch, embedder=refuse, cross_encoder=refuse)
        resolution = _resolve.resolve(
            "simulation twin", GRAPH, TOPIC_SET, {"digital twin": ["twin", "simulation"]}
        )
        assert resolution.via == "hybrid"
        assert resolution.label == "digital twin"
        assert "semantic" in (resolution.note or "")


@pytest.mark.real_resolver_loaders
class TestModelLoading:
    def test_the_ladder_and_the_overview_both_construct_the_configured_model(
        self, isolated_config, tmp_path, monkeypatch
    ):
        import sys
        import types

        class Alike:
            def encode(self, texts, show_progress_bar=False):
                return [1.0, 0.0] if isinstance(texts, str) else [[1.0, 0.0] for _ in texts]

        seen = []
        fake_st = types.ModuleType("sentence_transformers")
        fake_st.SentenceTransformer = lambda name: seen.append(name) or Alike()
        monkeypatch.setitem(sys.modules, "sentence_transformers", fake_st)
        monkeypatch.setattr(config, "RERANK", False)
        prepare(isolated_config)
        found = _resolve.resolve("cyber replica", GRAPH, TOPIC_SET, {}, min_similarity=0.2)
        assert (found.label, found.note, seen) == ("digital twin", None, [config.EMBEDDING_MODEL])
        out = tmp_path / "overview.md"
        build_discover(["digital twin"], out=str(out))
        assert "The opening sentence of p1" in out.read_text(encoding="utf-8")
        assert seen == [config.EMBEDDING_MODEL] * 2

    def test_the_reranker_loader_asks_for_the_configured_cross_encoder(
        self, isolated_config, monkeypatch
    ):
        from chitragupta.core.corpus import reranker

        class PrefersLearning:
            def predict(self, pairs):
                return [float("learning" in text) for _phrase, text in pairs]

        seen = []
        FakeModel.VECTORS = {"cyber replica": [1.0, 0.0]}
        discover_models(monkeypatch, embedder=lambda: FakeModel())
        monkeypatch.setattr(config, "RERANK", True)
        monkeypatch.setattr(
            reranker, "load_reranker", lambda name: seen.append(name) or PrefersLearning()
        )
        found = _resolve.resolve("cyber replica", GRAPH, TOPIC_SET, {}, min_similarity=0.2)
        assert found.label == "machine learning"
        assert seen == [config.RERANK_MODEL]


class TestDataLoading:
    def test_a_missing_graph_names_the_stage_to_run(self, isolated_config):
        with pytest.raises(_data.MissingArtefact, match="topic-graph"):
            _data.load_graph()

    def test_a_missing_topic_set_names_converge(self, isolated_config):
        write_artefacts(isolated_config, graph=GRAPH)
        with pytest.raises(_data.MissingArtefact, match="converge"):
            _data.load_topic_set()

    def test_top_terms_key_on_labels_not_ids(self, isolated_config):
        write_artefacts(isolated_config, topics=TOPICS_JSON)
        terms = _data.top_terms(TOPIC_SET)
        assert terms["digital twin"] == ["twin", "simulation"]

    def test_missing_topics_json_means_no_terms_not_an_error(self, isolated_config):
        assert _data.top_terms(TOPIC_SET) == {}

    def test_no_citekeys_means_no_ledger_visit(self, isolated_config):
        assert _data.entries_for([]) == {}

    def test_a_missing_ledger_names_sync(self, isolated_config):
        with pytest.raises(_data.MissingArtefact, match="corpus sync"):
            _data.entries_for(["p1"])

    def test_a_stale_artefact_citekey_refuses_instead_of_crashing(self, isolated_config):
        make_ledger(isolated_config, ["p1"])
        with pytest.raises(_data.MissingArtefact, match="no longer"):
            _data.entries_for(["p1", "vanished2020"])

    def test_a_stale_artefact_citekey_names_enrich_not_a_draft(self, isolated_config):
        make_ledger(isolated_config, ["p1"])
        with pytest.raises(_data.MissingArtefact) as refused:
            _data.entries_for(["p1", "vanished2020"])
        message = str(refused.value)
        assert "vanished2020" in message
        assert "enrich --stages embed,bertopic," in message
        assert "draft" not in message
        assert not message.startswith("'")

    def test_topics_of_inverts_the_membership(self, isolated_config):
        assert [t["label"] for t in _data.topics_of(TOPIC_SET)["p2"]] == [
            "digital twin",
            "machine learning",
        ]


class TestOverviewFile:
    def test_candidates_use_the_shared_sentence_rule(self):
        from chitragupta.core import sentences
        from chitragupta.core.corpus.discover import _overview

        text = (
            "\n  Smith et al. (2020) found X in every twin they measured. "
            "Short one. As Dr. Jones vs. Brown noted, Y holds in practice.\n"
        )
        low, high = _overview._SENTENCE_BOUNDS
        expected = [s for s in sentences.split(text) if low <= len(s) <= high]
        assert _overview._candidate_sentences({"k": text}) == [("k", s) for s in expected]
        assert len(expected) == 2

    def test_the_835_reproduction_verbatim_does_not_fragment(self, monkeypatch):
        from chitragupta.core.corpus.discover import _overview

        monkeypatch.setattr(_overview, "_SENTENCE_BOUNDS", (1, 400))
        text = "Smith et al. (2020) found X. As Dr. Jones vs. Brown noted, Y."
        assert _overview._candidate_sentences({"k": text}) == [("k", text)]

    def test_a_topic_without_a_centroid_gets_no_snippets(self, isolated_config, monkeypatch):
        from chitragupta.core.corpus.discover import _overview

        prepare(isolated_config)
        graph = json.loads(json.dumps(GRAPH))
        graph["topics"][0]["centroid"] = []
        assert _overview.snippets(TOPIC_SET["topics"][0]["members"], graph, "digital twin") == []

    def test_markdown_without_terms_or_edges_still_renders(self, isolated_config):
        from chitragupta.core.corpus.discover import _overview

        data = {
            "topic": {"label": "bare", "provenance": "seed", "size": 1, "terms": []},
            "members": [{"citekey": "p1", "score": 1.0, "entry": "entry", "topics": []}],
            "linked": {"overlap": [], "semantic": []},
        }
        text = _overview.build_markdown(data, quoted=[])
        assert "# bare" in text
        assert "none above the graph's floors" in text

    def test_every_line_of_a_snippet_is_in_the_block_quote(self, isolated_config):
        from chitragupta.core.corpus.discover import _overview

        data = {
            "topic": {"label": "bare", "provenance": "seed", "size": 1, "terms": []},
            "members": [],
            "linked": {"overlap": [], "semantic": []},
        }
        quoted = [{"sentence": "One line,\n\nand another.", "citekey": "p1"}]
        text = _overview.build_markdown(data, quoted=quoted)
        assert "> One line,\n>\n> and another.\n>   -- `p1`\n" in text

    def test_snippets_with_no_members_touch_no_sql(self, isolated_config):
        from chitragupta.core.corpus.discover import _overview

        assert _overview._parsed_texts([]) == {}


def degrade(monkeypatch):
    def refuse():
        raise ImportError("no sentence_transformers")

    discover_models(monkeypatch, embedder=refuse, cross_encoder=refuse)


class TestBuild:
    def test_the_view_is_returned_and_shown_once(self, isolated_config, emitted):
        prepare(isolated_config)
        payload = build_discover()
        (shown,) = emitted
        assert shown["kind"] == "discover_shown" and shown["payload"]["view"] == "list"
        assert payload == {
            "verb": "corpus discover",
            "command": "python -m chitragupta.corpus discover --json",
            "version": version(),
            **shown["payload"],
            "notes": [],
        }

    def test_the_phrase_is_the_words_as_given(self, isolated_config, emitted):
        prepare(isolated_config)
        payload = build_discover(["digital", "twin"])
        assert payload["view"] == "topic"
        assert payload["topic"]["label"] == "digital twin"
        assert "note" not in payload

    def test_a_degraded_resolution_notes_before_the_view_and_the_payload_keeps_it(
        self, isolated_config, emitted, monkeypatch
    ):
        prepare(isolated_config)
        degrade(monkeypatch)
        payload = build_discover(["simulation twin"])
        assert [event["kind"] for event in emitted] == ["discover_note", "discover_shown"]
        assert payload["note"] == emitted[0]["text"]
        assert "semantic resolution unavailable" in payload["note"]

    def test_a_pair_view_notes_each_degraded_part_once(self, isolated_config, emitted, monkeypatch):
        prepare(isolated_config)
        degrade(monkeypatch)
        payload = build_discover(why=["simulation twin", "machine learning"])
        assert payload["view"] == "why"
        notes = [event["text"] for event in emitted if event["kind"] == "discover_note"]
        assert len(notes) == 1
        assert "semantic resolution unavailable" in notes[0]

    def test_an_unwritable_out_is_a_verdict_after_the_view(
        self, isolated_config, emitted, tmp_path, monkeypatch
    ):
        prepare(isolated_config)
        discover_models(monkeypatch, embedder=lambda: None)
        target = tmp_path / "no-such-dir" / "overview.md"
        payload = build_discover(["digital twin"], out=str(target))
        assert payload["out_error"].startswith(f"Could not write the overview to {target}: ")
        assert discover_verdict(payload) == 1
        assert [event["kind"] for event in emitted] == ["discover_shown"]

    def test_a_written_out_or_none_at_all_is_verdict_zero(
        self, isolated_config, emitted, tmp_path, monkeypatch
    ):
        prepare(isolated_config)
        discover_models(monkeypatch, embedder=lambda: None)
        written = build_discover(["digital twin"], out=str(tmp_path / "overview.md"))
        assert "out_error" not in written
        assert discover_verdict(written) == 0
        assert discover_verdict(build_discover()) == 0

    @pytest.mark.parametrize(
        "options, refusal, code",
        [
            ({"origins": "bogus"}, UsageRefused, 1),
            ({"path": ["a", "b"], "family": "overlap", "origins": "emergent"}, UsageRefused, 2),
            ({"paper": "nope2020"}, NotFound, 1),
            ({"groups": 0}, UsageRefused, 2),
            ({"groups": 2}, NotFound, 1),
            ({"why": ["digital twin", "Digital Twin"]}, UsageRefused, 1),
            ({"compare": ["digital twin", "Digital Twin"]}, UsageRefused, 1),
            ({"phrase": ["digital twin"], "hops": "zero"}, UsageRefused, 2),
            ({"clusters": True}, NotFound, 1),
            ({"path": ["digital twin", "machine learning"]}, UsageRefused, 2),
        ],
    )
    def test_a_refusal_shows_nothing(self, isolated_config, emitted, options, refusal, code):
        prepare(isolated_config)
        with pytest.raises(refusal) as raised:
            build_discover(**options)
        assert raised.value.exit_code == code
        assert not [event for event in emitted if event["kind"] == "discover_shown"]

    def test_a_missing_artefact_is_not_found(self, isolated_config, emitted):
        with pytest.raises(NotFound, match="topic-graph"):
            build_discover()


class TestAnUnreadableArtefact:
    @pytest.mark.parametrize(
        "path, loader, stage",
        [
            ("TOPIC_GRAPH_PATH", _data.load_graph, "topic-graph"),
            ("TOPIC_SET_PATH", _data.load_topic_set, "converge"),
        ],
    )
    @pytest.mark.parametrize("text", ['{"topics": [{"lab', "[1, 2]", '{"n_docs": 4}', "\xff"])
    def test_a_torn_or_misshapen_artefact_names_the_stage(
        self, isolated_config, path, loader, stage, text
    ):
        isolated_config.CONTENT_DIR.mkdir(parents=True, exist_ok=True)
        getattr(isolated_config, path).write_bytes(text.encode("latin-1"))
        with pytest.raises(_data.MissingArtefact, match=stage):
            loader()

    def test_a_torn_topics_json_names_bertopic(self, isolated_config):
        write_artefacts(isolated_config)
        isolated_config.TOPICS_PATH.write_text('{"topic_info": [', encoding="utf-8")
        with pytest.raises(_data.MissingArtefact, match="bertopic"):
            _data.top_terms(TOPIC_SET)

    def test_the_command_exits_one_not_a_traceback(self, isolated_config, emitted):
        prepare(isolated_config)
        isolated_config.TOPIC_GRAPH_PATH.write_text('{"topics": [', encoding="utf-8")
        with pytest.raises(NotFound) as raised:
            build_discover()
        assert raised.value.exit_code == 1


def renamed_topic_set():
    renamed = json.loads(json.dumps(TOPIC_SET))
    renamed["topics"][0]["label"] = "digital twins"
    return renamed


class TestAGraphStaleAgainstTheTopicSet:
    def prepare_stale(self, cfg):
        from chitragupta.core.corpus.enrich import topic_mcl

        labels = [topic["label"] for topic in GRAPH["topics"]]
        graph = {
            **GRAPH,
            "communities": topic_mcl.communities(
                labels, GRAPH["edges_overlap"], GRAPH["edges_semantic"]
            ),
            "hierarchy": [
                {"id": "node-0", "a": labels[0], "b": labels[1], "distance": 0.5},
            ],
        }
        write_artefacts(cfg, graph=graph, topic_set=renamed_topic_set(), topics=TOPICS_JSON)
        make_ledger(cfg, ["p1", "p2", "p3", "p4"])

    @pytest.mark.parametrize(
        "options",
        [
            {"clusters": True},
            {"groups": 2},
            {"why": ["digital twins", "machine learning"]},
            {"compare": ["digital twins", "machine learning"]},
            {"path": ["digital twins", "machine learning"], "family": "overlap"},
            {"phrase": ["machine learning"], "hops": "1"},
        ],
    )
    def test_every_analytics_view_refuses_and_names_the_stage(
        self, isolated_config, emitted, options
    ):
        self.prepare_stale(isolated_config)
        with pytest.raises(_data.MissingArtefact, match="topic-graph") as raised:
            build_discover(**options)
        assert "stale" in str(raised.value)
        assert not [event for event in emitted if event["kind"] == "discover_shown"]


class TestOneViewAtATime:
    @pytest.mark.parametrize(
        "options, said",
        [
            ({"clusters": True, "groups": 2}, "--groups is its own view"),
            ({"phrase": ["digital twin"], "paper": "p1"}, "--paper is its own view"),
            ({"paper": "p1", "clusters": True}, "--clusters is its own view"),
            ({"groups": 2, "path": ["a", "b"], "family": "overlap"}, "--groups is its own view"),
            ({"compare": ["a", "b"], "clusters": True}, "--compare is its own view"),
            ({"hops": "2"}, "--hops needs a phrase"),
            ({"paper": "p1", "hops": "2"}, "--hops needs a phrase"),
            ({"phrase": ["digital twin"], "family": "overlap"}, "--family"),
            ({"out": "overview.md"}, "--out"),
            ({"groups": 2, "out": "overview.md"}, "--out"),
            ({"phrase": ["digital twin"], "k": 0}, "--k"),
            ({"phrase": ["digital twin"], "k": -3}, "--k"),
        ],
    )
    def test_a_combination_that_drops_a_flag_is_refused(
        self, isolated_config, emitted, options, said
    ):
        prepare(isolated_config)
        with pytest.raises(UsageRefused, match=said) as raised:
            build_discover(**options)
        assert raised.value.exit_code == 2
        assert not emitted

    @pytest.mark.parametrize(
        "options, view",
        [
            ({"phrase": ["digital twin"], "hops": "1", "family": "overlap"}, "hops"),
            ({"clusters": True, "inflation": 2.0}, "clusters"),
            ({"phrase": ["digital twin"], "k": 3}, "topic"),
        ],
    )
    def test_a_modifier_with_its_view_still_runs(self, isolated_config, options, view):
        from chitragupta.core.corpus.enrich import topic_mcl

        prepare(isolated_config)
        labels = [topic["label"] for topic in GRAPH["topics"]]
        graph = {
            **GRAPH,
            "communities": topic_mcl.communities(
                labels, GRAPH["edges_overlap"], GRAPH["edges_semantic"]
            ),
        }
        write_artefacts(isolated_config, graph=graph)
        assert build_discover(**options)["view"] == view

    def test_a_path_with_its_family_reaches_its_view(self, isolated_config):
        prepare(isolated_config)
        with pytest.raises(NotFound, match="path matrices"):
            build_discover(path=["digital twin", "machine learning"], family="semantic")
