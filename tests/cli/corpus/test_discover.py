import json

import pytest

from chitragupta.cli._run import notices
from chitragupta.cli.corpus import discover
from chitragupta.core import config, events
from chitragupta.core.corpus.discover import _overview, _resolve, build_discover
from chitragupta.core.corpus.discover._views import show
from chitragupta.core.corpus.ledger_refusals import NoLedger
from chitragupta.core.draft import retrieval

from tests.cli._refusal import refusal_in
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.cli.corpus.test_discover_path_cli import prepare as prepare_paths
from tests.core.corpus.test_discover import (
    GRAPH,
    TOPIC_SET,
    TOPICS_JSON,
    FakeModel,
    degrade,
    make_ledger,
    prepare,
    write_artefacts,
)
from tests.core.corpus.test_discover_clusters import graph as cluster_graph
from tests.core.corpus.test_discover_clusters import topic_set as cluster_topic_set
from tests.core.corpus.test_discover_groups import grouped_graph


class TestDataLoading:
    def test_the_missing_ledger_refusal_reaches_the_cli(self, isolated_config, capsys):
        write_artefacts(isolated_config, graph=GRAPH, topic_set=TOPIC_SET)
        assert discover.main(["digital twin"]) == 1
        assert "corpus sync" in capsys.readouterr().err


class TestListView:
    def test_lists_every_topic_with_provenance_and_size(self, isolated_config, capsys):
        prepare(isolated_config)
        assert discover.main([]) == 0
        out = capsys.readouterr().out
        assert "digital twin" in out and "seed" in out
        assert "machine learning" in out and "emergent" in out

    def test_json_lists_the_same_topics(self, isolated_config, capsys):
        prepare(isolated_config)
        assert discover.main(["--json"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert [t["label"] for t in data["topics"]] == ["digital twin", "machine learning"]

    def test_a_missing_artefact_exits_one_and_names_the_fix(self, isolated_config, capsys):
        assert discover.main([]) == 1
        assert "topic-graph" in capsys.readouterr().err

    def test_a_missing_artefact_under_json_prints_its_refusal_document(
        self, isolated_config, capsys
    ):
        assert discover.main(["--json"]) == 1
        streams = capsys.readouterr()
        refusal_in(streams.out, "corpus discover", "not_found", 1)
        assert "topic-graph" in streams.err


class TestTopicView:
    def test_members_carry_ledger_detail_and_their_other_topics(self, isolated_config, capsys):
        prepare(isolated_config)
        assert discover.main(["digital twin"]) == 0
        out = capsys.readouterr().out
        assert "Title of p1" in out
        assert "machine learning" in out

    def test_linked_topics_show_both_edge_families_with_evidence(self, isolated_config, capsys):
        prepare(isolated_config)
        discover.main(["digital twin"])
        out = capsys.readouterr().out
        assert "via: p2" in out
        assert "bridge: p2 <-> p3" in out

    def test_json_records_the_resolution_rung(self, isolated_config, capsys):
        prepare(isolated_config)
        assert discover.main(["digital", "twin", "--json"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert data["resolved_via"] == "exact"
        assert data["topic"]["label"] == "digital twin"
        assert [m["citekey"] for m in data["members"]] == ["p1", "p2"]

    def test_search_fallback_is_labelled_and_annotated(self, isolated_config, capsys, monkeypatch):
        from chitragupta.core.draft import retrieval

        prepare(isolated_config)

        def refuse():
            raise ImportError("no sentence_transformers")

        monkeypatch.setattr(_resolve, "_load_model", refuse)
        monkeypatch.setattr(
            retrieval,
            "search",
            lambda query, k=5: [
                retrieval.SearchResult(citekey="p3", title="Title of p3", score=1.2, snippet="...")
            ],
        )
        assert discover.main(["entirely unrelated question", "--json"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert data["resolved_via"] == "search"
        assert data["results"][0]["citekey"] == "p3"
        assert [t["label"] for t in data["results"][0]["topics"]] == ["machine learning"]

    def test_a_phrase_nothing_answers_exits_one_with_near_misses(
        self, isolated_config, capsys, monkeypatch
    ):
        from chitragupta.core.draft import retrieval

        prepare(isolated_config)

        def refuse():
            raise ImportError("no")

        monkeypatch.setattr(_resolve, "_load_model", refuse)
        monkeypatch.setattr(retrieval, "search", lambda query, k=5: [])
        assert discover.main(["zzz qqq"]) == 1
        assert "digital twin" in capsys.readouterr().err

    def test_an_unanswerable_phrase_under_json_prints_its_refusal_document(
        self, isolated_config, capsys, monkeypatch
    ):
        from chitragupta.core.draft import retrieval

        prepare(isolated_config)

        def refuse():
            raise ImportError("no")

        monkeypatch.setattr(_resolve, "_load_model", refuse)
        monkeypatch.setattr(retrieval, "search", lambda query, k=5: [])
        assert discover.main(["zzz qqq", "--json"]) == 1
        streams = capsys.readouterr()
        refusal_in(streams.out, "corpus discover", "not_found", 1)
        assert "digital twin" in streams.err


class TestRenderEdgeCases:
    def test_the_list_view_names_uncovered_papers(self, isolated_config, capsys):
        topic_set = dict(TOPIC_SET)
        topic_set["uncovered"] = ["orphan2019"]
        write_artefacts(isolated_config, graph=GRAPH, topic_set=topic_set, topics=TOPICS_JSON)
        make_ledger(isolated_config, ["p1", "p2", "p3", "p4"])
        discover.main([])
        assert "orphan2019" in capsys.readouterr().out

    def test_a_topic_with_no_edges_says_so(self, isolated_config, capsys):
        graph = dict(GRAPH)
        graph["edges_overlap"] = []
        graph["edges_semantic"] = []
        write_artefacts(isolated_config, graph=graph, topic_set=TOPIC_SET, topics=TOPICS_JSON)
        make_ledger(isolated_config, ["p1", "p2", "p3", "p4"])
        discover.main(["digital twin"])
        assert "none above the graph's floors" in capsys.readouterr().out

    def test_a_topic_with_no_terms_renders_without_a_terms_line(self, isolated_config, capsys):
        write_artefacts(isolated_config, graph=GRAPH, topic_set=TOPIC_SET)
        make_ledger(isolated_config, ["p1", "p2", "p3", "p4"])
        discover.main(["digital twin"])
        assert "terms:" not in capsys.readouterr().out

    def test_a_search_hit_outside_every_topic_gets_no_topics_line(
        self, isolated_config, capsys, monkeypatch
    ):
        from chitragupta.core.draft import retrieval

        prepare(isolated_config)

        def refuse():
            raise ImportError("no")

        monkeypatch.setattr(_resolve, "_load_model", refuse)
        monkeypatch.setattr(
            retrieval,
            "search",
            lambda query, k=5: [
                retrieval.SearchResult(citekey="stray2018", title="Stray", score=0.5, snippet="...")
            ],
        )
        assert discover.main(["entirely unrelated question"]) == 0
        assert "topics:" not in capsys.readouterr().out.split("stray2018")[-1]

    def test_search_without_a_note_carries_none(self, isolated_config, capsys, monkeypatch):
        from chitragupta.core.draft import retrieval

        prepare(isolated_config)
        FakeModel.VECTORS = {"far away phrase": [0.5, 0.5]}
        monkeypatch.setattr(_resolve, "_load_model", lambda: FakeModel())
        monkeypatch.setattr(
            retrieval,
            "search",
            lambda query, k=5: [
                retrieval.SearchResult(citekey="p4", title="Title of p4", score=0.9, snippet="...")
            ],
        )
        assert discover.main(["far away phrase", "--json"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert data["resolved_via"] == "search"
        assert "note" not in data


class TestPaperView:
    def test_shows_the_papers_topics(self, isolated_config, capsys):
        prepare(isolated_config)
        assert discover.main(["--paper", "p2"]) == 0
        out = capsys.readouterr().out
        assert "digital twin" in out and "machine learning" in out

    def test_an_unknown_citekey_exits_one(self, isolated_config, capsys):
        prepare(isolated_config)
        assert discover.main(["--paper", "nope2020"]) == 1
        assert "nope2020" in capsys.readouterr().err

    def test_an_unknown_citekey_under_json_prints_its_refusal_document(
        self, isolated_config, capsys
    ):
        prepare(isolated_config)
        assert discover.main(["--paper", "nope2020", "--json"]) == 1
        streams = capsys.readouterr()
        document = refusal_in(streams.out, "corpus discover", "not_found", 1)
        assert (
            document["command"] == "python -m chitragupta.corpus discover --paper nope2020 --json"
        )
        assert "nope2020" in streams.err

    def test_json_shape(self, isolated_config, capsys):
        prepare(isolated_config)
        discover.main(["--paper", "p1", "--json"])
        data = json.loads(capsys.readouterr().out)
        assert data["citekey"] == "p1"
        assert [t["label"] for t in data["topics"]] == ["digital twin"]


class TestOverviewFile:
    def test_out_writes_markdown_with_verbatim_snippets(
        self, isolated_config, tmp_path, monkeypatch
    ):
        from chitragupta.core.corpus.discover import _overview

        prepare(isolated_config)
        FakeModel.VECTORS = {}

        def fake_model():
            raise ImportError("snippets should degrade, not fail")

        monkeypatch.setattr(_overview, "_load_model", fake_model)
        out = tmp_path / "overview.md"
        assert discover.main(["digital twin", "--out", str(out)]) == 0
        text = out.read_text(encoding="utf-8")
        assert "# digital twin" in text
        assert "Title of p1" in text
        assert "machine learning" in text  # linked topic
        assert "snippet" in text.lower()  # the degradation note names what is absent

    def test_snippets_quote_member_sentences_verbatim(self, isolated_config, tmp_path, monkeypatch):
        from chitragupta.core.corpus.discover import _overview

        prepare(isolated_config)

        class SnippetModel:
            def encode(self, texts, show_progress_bar=False):
                return [
                    [1.0, 0.0] if "p1" in t else [0.0, 1.0]
                    for t in (texts if isinstance(texts, list) else [texts])
                ]

        monkeypatch.setattr(_overview, "_load_model", lambda: SnippetModel())
        out = tmp_path / "overview.md"
        assert discover.main(["digital twin", "--out", str(out)]) == 0
        text = out.read_text(encoding="utf-8")
        assert "The opening sentence of p1 runs long enough to quote." in text
        assert "`p1`" in text

    def test_a_citation_abbreviation_does_not_cut_a_snippet(
        self, isolated_config, tmp_path, monkeypatch
    ):
        from chitragupta.core.corpus.discover import _overview

        prepare(isolated_config)
        first = "Smith et al. (2020) found X in every twin they measured."
        second = "As Dr. Jones vs. Brown noted, Y holds for p1 too."
        (isolated_config.CONTENT_DIR / "parsed" / "p1.txt").write_text(
            f"{first} {second}", encoding="utf-8"
        )

        class SnippetModel:
            def encode(self, texts, show_progress_bar=False):
                return [[1.0, 0.0] for _ in texts]

        monkeypatch.setattr(_overview, "_load_model", lambda: SnippetModel())
        out = tmp_path / "overview.md"
        assert discover.main(["digital twin", "--out", str(out)]) == 0
        quoted = [
            line[2:]
            for line in out.read_text(encoding="utf-8").splitlines()
            if line.startswith("> ")
        ]
        assert first in quoted
        assert second in quoted
        assert not any(line.endswith((" al.", " Dr.", " vs.")) for line in quoted)

    def test_a_topic_with_no_parsed_text_says_so(self, isolated_config, tmp_path, monkeypatch):
        prepare(isolated_config)
        for member in ("p1", "p2"):
            (isolated_config.CONTENT_DIR / "parsed" / f"{member}.txt").unlink()
        out = tmp_path / "overview.md"
        assert discover.main(["digital twin", "--out", str(out)]) == 0
        assert "No member paper has parsed text" in out.read_text(encoding="utf-8")

    def test_an_unwritable_out_path_exits_one_naming_it(
        self, isolated_config, tmp_path, capsys, monkeypatch
    ):
        from chitragupta.core.corpus.discover import _overview

        prepare(isolated_config)

        def refuse():
            raise ImportError("no")

        monkeypatch.setattr(_overview, "_load_model", refuse)
        target = tmp_path / "no-such-dir" / "overview.md"
        assert discover.main(["digital twin", "--out", str(target)]) == 1
        streams = capsys.readouterr()
        assert str(target) in streams.err
        assert str(target) not in streams.out

    def test_an_unwritable_out_path_leaves_json_stdout_parseable(
        self, isolated_config, tmp_path, capsys, monkeypatch
    ):
        from chitragupta.core.corpus.discover import _overview

        prepare(isolated_config)

        def refuse():
            raise ImportError("no")

        monkeypatch.setattr(_overview, "_load_model", refuse)
        target = tmp_path / "no-such-dir" / "overview.md"
        assert discover.main(["digital twin", "--json", "--out", str(target)]) == 1
        streams = capsys.readouterr()
        assert json.loads(streams.out)["topic"]["label"] == "digital twin"
        assert str(target) in streams.err

    def test_a_graph_stale_against_the_topic_set_refuses(self, isolated_config, capsys):
        graph = json.loads(json.dumps(GRAPH))
        graph["topics"] = [t for t in graph["topics"] if t["label"] != "digital twin"]
        write_artefacts(isolated_config, graph=graph, topic_set=TOPIC_SET, topics=TOPICS_JSON)
        make_ledger(isolated_config, ["p1", "p2", "p3", "p4"])
        assert discover.main(["digital twin"]) == 1
        assert "topic-graph" in capsys.readouterr().err

    def test_nothing_is_written_without_the_flag(self, isolated_config, tmp_path, capsys):
        prepare(isolated_config)
        discover.main(["digital twin"])
        assert not list(tmp_path.glob("*.md"))
        assert not list((tmp_path / "content").glob("*.md"))


class TestCorpusWiring:
    def test_the_corpus_layer_dispatches_discover(self, isolated_config, capsys):
        from chitragupta.cli import corpus

        prepare(isolated_config)
        assert corpus.main(["discover"]) == 0
        assert "digital twin" in capsys.readouterr().out


class TestSearchAnnouncesSpelling:
    @pytest.fixture
    def fallback(self, isolated_config, monkeypatch):
        from chitragupta.core.draft import retrieval, retrieval_spelling

        prepare(isolated_config)

        def refuse():
            raise ImportError("no sentence_transformers")

        monkeypatch.setattr(_resolve, "_load_model", refuse)
        monkeypatch.setattr(
            retrieval,
            "search",
            lambda query, k=5: [
                retrieval.SearchResult(citekey="p3", title="Title of p3", score=1.2, snippet="...")
            ],
        )
        monkeypatch.setattr(retrieval_spelling, "vocabulary", lambda _: {"structural": 3})

    def test_a_correction_is_announced_on_stderr(self, fallback, capsys, monkeypatch):
        monkeypatch.setattr(config, "SPELLING_CORRECTION", True)
        with notices():
            assert discover.main(["strucutral", "--json"]) == 0
        captured = capsys.readouterr()
        assert "[note] spelling: searched 'structural' for 'strucutral'" in captured.err
        assert json.loads(captured.out)["resolved_via"] == "search"

    def test_nothing_is_announced_with_correction_off(self, fallback, capsys):
        with notices():
            assert discover.main(["strucutral", "--json"]) == 0
        assert "[note]" not in capsys.readouterr().err

    def test_an_acronym_expansion_is_not_announced_here(self, fallback, capsys, monkeypatch):
        from chitragupta.core.draft import acronyms

        monkeypatch.setattr(acronyms, "load_vocabulary", lambda: {"DT": "digital twin"})
        monkeypatch.setattr(config, "ACRONYM_EXPANSION", True)
        with notices():
            assert discover.main(["DT", "strucutral", "--json"]) == 0
        assert "acronym" not in capsys.readouterr().err


def one_hit(monkeypatch):
    monkeypatch.setattr(
        retrieval,
        "search",
        lambda query, k=5: [
            retrieval.SearchResult(citekey="p3", title="Title of p3", score=1.2, snippet="...")
        ],
    )


def a_view(view, cfg, monkeypatch, tmp_path):
    prepare(cfg)
    if view == "search":
        degrade(monkeypatch)
        one_hit(monkeypatch)
        return build_discover(["entirely unrelated question"])
    if view == "groups":
        write_artefacts(cfg, graph=grouped_graph(), topic_set=TOPIC_SET)
        return build_discover(groups=1)
    if view == "clusters":
        full = dict(cluster_graph(), n_docs=9, hierarchy=[])
        write_artefacts(cfg, graph=full, topic_set=dict(cluster_topic_set(), n_docs=9))
        return build_discover(clusters=True)
    if view == "path":
        prepare_paths(cfg)
        return build_discover(path=["A", "Z"], family="overlap")
    return {
        "list": lambda: build_discover(),
        "topic": lambda: build_discover(["digital twin"]),
        "paper": lambda: build_discover(paper="p2"),
        "why": lambda: build_discover(why=["digital twin", "machine learning"]),
        "hops": lambda: build_discover(["machine learning"], hops="all"),
        "compare": lambda: build_discover(compare=["digital twin", "machine learning"]),
        "written": lambda: build_discover(html=str(tmp_path / "topics.html")),
    }[view]()


VIEWS = (
    "list",
    "topic",
    "search",
    "paper",
    "why",
    "groups",
    "hops",
    "clusters",
    "path",
    "compare",
    "written",
)


class TestRenderText:
    @pytest.mark.parametrize("view", VIEWS)
    def test_each_view_renders_from_its_payload_alone(
        self, view, isolated_config, monkeypatch, tmp_path
    ):
        payload = a_view(view, isolated_config, monkeypatch, tmp_path)
        assert payload["view"] == view
        assert_renders_from_its_payload(discover.render_text, payload, tmp_path, monkeypatch)

    @pytest.mark.parametrize("view", VIEWS)
    def test_the_text_is_what_main_prints(
        self, view, isolated_config, monkeypatch, tmp_path, capsys
    ):
        payload = a_view(view, isolated_config, monkeypatch, tmp_path)
        monkeypatch.setattr(discover, "build_discover", lambda *_a, **_k: show(payload))
        assert discover.main([]) == 0
        assert capsys.readouterr().out == discover.render_text(payload)

    def test_a_written_export_is_one_line(self):
        assert discover.render_text({"view": "written", "written": "x"}) == "written: x\n"


class TestTheJsonFields:
    def test_the_topic_views_note_prints_as_text_and_last_in_json(
        self, isolated_config, capsys, monkeypatch
    ):
        prepare(isolated_config)
        degrade(monkeypatch)
        assert discover.main(["simulation twin"]) == 0
        text = capsys.readouterr().out
        assert text.startswith("note: semantic resolution unavailable")
        assert discover.main(["simulation twin", "--json"]) == 0
        printed = json.loads(capsys.readouterr().out)
        assert list(printed)[-2:] == ["note", "notes"]
        assert text.startswith(f"note: {printed['note']}\n")
        assert printed["view"] == "topic"

    def test_the_search_view_keeps_the_note_it_printed_before(
        self, isolated_config, capsys, monkeypatch
    ):
        prepare(isolated_config)
        degrade(monkeypatch)
        one_hit(monkeypatch)
        assert discover.main(["entirely unrelated question", "--json"]) == 0
        printed = json.loads(capsys.readouterr().out)
        assert "semantic resolution unavailable" in printed["note"]
        assert printed["view"] == "search"

    def test_an_out_error_is_stderr_and_not_json(
        self, isolated_config, capsys, monkeypatch, tmp_path
    ):
        prepare(isolated_config)
        monkeypatch.setattr(_overview, "_load_model", lambda: None)
        target = tmp_path / "no-such-dir" / "overview.md"
        assert discover.main(["digital twin", "--json", "--out", str(target)]) == 1
        streams = capsys.readouterr()
        assert "out_error" not in json.loads(streams.out)
        assert streams.err.startswith(f"Could not write the overview to {target}: ")


class TestTheSink:
    def test_an_event_discover_does_not_print_reaches_the_callers_sink(
        self, isolated_config, monkeypatch, capsys
    ):
        def build(*_args, **_options):
            events.report("from below")
            return {"view": "written", "written": "x"}

        monkeypatch.setattr(discover, "build_discover", build)
        found = []
        with events.sink(found.append):
            assert discover.main([]) == 0
        assert [event["text"] for event in found] == ["from below"]
        assert capsys.readouterr().out == ""

    def test_a_refusal_discover_does_not_raise_itself_escapes(self, isolated_config, monkeypatch):
        def build(*_args, **_options):
            raise NoLedger("no ledger here")

        monkeypatch.setattr(discover, "build_discover", build)
        with pytest.raises(NoLedger):
            discover.main([])


class TestOneDict:
    def test_the_text_is_rendered_from_the_printed_document(self, isolated_config, capsys):
        prepare(isolated_config)
        document = assert_same_dict("corpus discover", ["digital", "twin"], capsys)
        assert (document["view"], document["notes"]) == ("topic", [])
        assert document["command"] == "python -m chitragupta.corpus discover digital twin --json"
