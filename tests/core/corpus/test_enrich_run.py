import logging
import sys
import types
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.corpus.enrich import (
    _scope,
    docling_parse,
    embed_index,
    keyword_extract,
    run,
    stages,
    topic_converge,
    topic_graph,
    topic_model,
    topic_seeding,
)
from chitragupta.core.corpus.enrich.corpus import CorpusDoc
from chitragupta.core.runlock import AlreadyRunning
from tests.conftest import reported
from tests.kits.corpus import stub_enrich_corpus, stub_enrich_stage


def make_args(**overrides):
    ns = types.SimpleNamespace(
        target="host",
        stages=",".join(run.STAGE_ORDER),
        for_draft=None,
    )
    for k, v in overrides.items():
        setattr(ns, k, v)
    return ns


class TestStageDocling:
    def test_ok_when_no_errors(self, monkeypatch):
        monkeypatch.setattr(docling_parse, "parse_corpus", lambda docs: {"a": "ok: /x"})
        result = stages.stage_docling([], make_args())
        assert result["status"] == "ok"

    def test_partial_when_any_error(self, monkeypatch):
        monkeypatch.setattr(
            docling_parse, "parse_corpus", lambda docs: {"a": "ok: /x", "b": "error: boom"}
        )
        result = stages.stage_docling([], make_args())
        assert result["status"] == "partial"


class TestStageEmbed:
    def test_ok(self, monkeypatch):
        monkeypatch.setattr(embed_index, "build_index", lambda docs: {"a": 3})
        result = stages.stage_embed([], make_args())
        assert result == {"status": "ok", "detail": {"a": 3}}


class TestAStageWithoutTheEnrichExtra:
    @staticmethod
    def _run(monkeypatch, name, exc):
        def stage(docs, args):
            raise exc

        monkeypatch.setitem(stages.STAGE_FUNCS, name, stage)
        return run._run_stage(name, [], make_args())

    @pytest.mark.parametrize(
        "name, module",
        [("embed", "chromadb"), ("bertopic", "bertopic"), ("topic-graph", "scipy.stats")],
    )
    def test_is_skipped_and_names_the_install_step(self, monkeypatch, name, module):
        outcome = self._run(monkeypatch, name, ModuleNotFoundError("gone", name=module))
        assert outcome["status"] == "skipped"
        assert module in outcome["detail"]["reason"]
        assert "chitragupta install enrich" in outcome["detail"]["reason"]

    @pytest.mark.parametrize("module", ["onnxruntime", None])
    def test_a_broken_install_is_still_an_error(self, monkeypatch, module):
        outcome = self._run(monkeypatch, "embed", ModuleNotFoundError("gone", name=module))
        assert outcome["status"] == "error"

    def test_the_real_embed_stage_is_skipped(self, isolated_config, monkeypatch):
        monkeypatch.setitem(sys.modules, "chromadb", None)
        assert run._run_stage("embed", [], make_args())["status"] == "skipped"


class TestStageBertopic:
    def test_ok_shapes_detail(self, isolated_config, monkeypatch):
        monkeypatch.setattr(
            topic_model,
            "run_topic_model",
            lambda docs: {"n_docs": 2, "assignments": {"a": -1, "b": -1}, "topic_info": [1, 2, 3]},
        )
        result = stages.stage_bertopic([], make_args())
        assert result["status"] == "ok"
        assert result["detail"] == {"n_docs": 2, "assignments": {"a": -1, "b": -1}}
        assert "topic_info" not in result["detail"]

    def test_the_seed_list_never_reaches_the_clustering(self, isolated_config, monkeypatch):
        isolated_config.SEED_TOPICS_PATH.parent.mkdir(parents=True, exist_ok=True)
        isolated_config.SEED_TOPICS_PATH.write_text('topics = ["digital twin"]', encoding="utf-8")
        seen = {}
        monkeypatch.setattr(
            topic_model,
            "run_topic_model",
            lambda docs, **kw: (
                seen.update(kw=kw) or {"n_docs": 0, "assignments": {}, "topic_info": []}
            ),
        )
        stages.stage_bertopic([], make_args())
        assert seen["kw"] == {}


class TestStageExtractKeywords:
    def test_delegates_to_keyword_extract(self, monkeypatch):
        monkeypatch.setattr(
            keyword_extract, "run_stage", lambda docs: {"status": "ok", "detail": {"phrases": 3}}
        )
        result = stages.stage_extract_keywords([], make_args())
        assert result == {"status": "ok", "detail": {"phrases": 3}}

    def test_runs_after_bertopic_and_before_seed_topics(self):
        order = run.STAGE_ORDER
        assert order.index("bertopic") < order.index("extract-keywords")
        assert order.index("extract-keywords") < order.index("seed-topics")

    def test_refused_with_a_draft_scope(self):
        assert "extract-keywords" in _scope.SCOPE_REFUSED


class TestStageSeedTopics:
    def test_skipped_when_the_author_wrote_no_seed_file(self, isolated_config):
        result = stages.stage_seed_topics([], make_args())
        assert result["status"] == "skipped"
        assert "no seed topics" in result["detail"]["reason"]

    def test_ok_shapes_detail_as_counts(self, isolated_config, monkeypatch):
        isolated_config.SEED_TOPICS_PATH.parent.mkdir(parents=True, exist_ok=True)
        isolated_config.SEED_TOPICS_PATH.write_text('topics = ["digital twin"]', encoding="utf-8")
        monkeypatch.setattr(
            topic_seeding,
            "run_topic_seeding",
            lambda docs, phrases: {
                "n_docs": 3,
                "topics": [
                    {
                        "phrase": "digital twin",
                        "matches": [{"citekey": "a", "score": 0.9}, {"citekey": "b", "score": 0.7}],
                    }
                ],
                "unmatched": ["c"],
            },
        )
        result = stages.stage_seed_topics([], make_args())
        assert result["status"] == "ok"
        assert result["detail"] == {"n_docs": 3, "matched": {"digital twin": 2}, "unmatched": 1}


class TestSeedPhraseUnion:
    def _capture(self, monkeypatch, module, func_name):
        seen = {}
        monkeypatch.setattr(
            module,
            func_name,
            lambda docs, phrases: (
                seen.update(phrases=phrases) or {"n_docs": 0, "topics": [], "unmatched": []}
            ),
        )
        return seen

    def test_seed_topics_reads_both_files(self, isolated_config, monkeypatch):
        isolated_config.SEED_TOPICS_PATH.parent.mkdir(parents=True, exist_ok=True)
        isolated_config.SEED_TOPICS_PATH.write_text(
            'topics = ["Digital Twin", "IoT"]', encoding="utf-8"
        )
        isolated_config.KEYWORDS_PATH.write_text(
            'topics = ["digital twin", "edge computing"]', encoding="utf-8"
        )
        seen = self._capture(monkeypatch, topic_seeding, "run_topic_seeding")
        result = stages.stage_seed_topics([], make_args())
        assert result["status"] == "ok"
        assert seen["phrases"] == ("Digital Twin", "IoT", "edge computing")

    def test_extracted_keywords_alone_run_the_stage(self, isolated_config, monkeypatch):
        isolated_config.KEYWORDS_PATH.parent.mkdir(parents=True, exist_ok=True)
        isolated_config.KEYWORDS_PATH.write_text(
            'topics = ["federated learning"]', encoding="utf-8"
        )
        seen = self._capture(monkeypatch, topic_seeding, "run_topic_seeding")
        result = stages.stage_seed_topics([], make_args())
        assert result["status"] == "ok"
        assert seen["phrases"] == ("federated learning",)

    def test_converge_reads_the_same_union(self, isolated_config, monkeypatch):
        isolated_config.SEED_TOPICS_PATH.parent.mkdir(parents=True, exist_ok=True)
        isolated_config.SEED_TOPICS_PATH.write_text('topics = ["Digital Twin"]', encoding="utf-8")
        isolated_config.KEYWORDS_PATH.write_text('topics = ["edge computing"]', encoding="utf-8")
        seen = {}
        monkeypatch.setattr(
            topic_converge,
            "run_stage",
            lambda docs, phrases: seen.update(phrases=phrases) or {"status": "ok", "detail": {}},
        )
        stages.stage_converge([], make_args())
        assert seen["phrases"] == ("Digital Twin", "edge computing")

    def test_skip_message_names_both_sources(self, isolated_config):
        result = stages.stage_seed_topics([], make_args())
        assert result["status"] == "skipped"
        reason = result["detail"]["reason"]
        assert str(isolated_config.SEED_TOPICS_PATH) in reason
        assert str(isolated_config.KEYWORDS_PATH) in reason


class TestDraftCitekeys:
    def test_repeats_collapse_and_both_syntaxes_are_read(self, tmp_path):
        draft = tmp_path / "d.md"
        draft.write_text("[@a2024] again [@a2024], and \\citep{b2025} too.\n", encoding="utf-8")
        assert _scope.draft_citekeys(draft) == {"a2024", "b2025"}

    def test_a_citation_wrapped_across_lines_contributes_every_key(self, tmp_path):
        draft = tmp_path / "d.md"
        draft.write_text("A well-supported claim \\citep{a2024,\n    b2025}.\n", encoding="utf-8")
        assert _scope.draft_citekeys(draft) == {"a2024", "b2025"}

    def test_a_citation_inside_a_code_fence_is_not_one(self, tmp_path):
        draft = tmp_path / "d.md"
        draft.write_text(
            "Real [@a2024].\n\n```python\n@dataclass\nclass X: ...\n```\n", encoding="utf-8"
        )
        assert _scope.draft_citekeys(draft) == {"a2024"}


class TestStageConverge:
    def test_it_passes_the_seed_list_through(self, isolated_config, monkeypatch):
        isolated_config.SEED_TOPICS_PATH.parent.mkdir(parents=True, exist_ok=True)
        isolated_config.SEED_TOPICS_PATH.write_text('topics = ["digital twin"]', encoding="utf-8")
        seen = {}
        monkeypatch.setattr(
            topic_converge,
            "run_stage",
            lambda docs, phrases: seen.update(phrases=phrases) or {"status": "ok"},
        )
        assert stages.stage_converge([], make_args()) == {"status": "ok"}
        assert seen["phrases"] == ("digital twin",)


class TestStageTopicGraph:
    def test_it_passes_the_docs_through(self, monkeypatch):
        seen = {}
        monkeypatch.setattr(
            topic_graph,
            "run_stage",
            lambda docs: seen.update(docs=docs) or {"status": "ok"},
        )
        assert stages.stage_topic_graph(["doc"], make_args()) == {"status": "ok"}
        assert seen["docs"] == ["doc"]


def ok(detail):
    return lambda docs, args: {"status": "ok", "detail": detail}


@pytest.fixture
def one_doc(isolated_config, monkeypatch):
    stub_enrich_corpus(monkeypatch, [CorpusDoc(citekey="a", title="t", pdf_path=None)])


class TestBuildEnrich:
    def test_runs_the_selected_stages_in_order_and_returns_their_outcomes(
        self, one_doc, monkeypatch
    ):
        stub_enrich_stage(monkeypatch, "docling", ok("d"))
        stub_enrich_stage(monkeypatch, "embed", ok({"a": 3}))

        payload = run.build_enrich(stages="embed,docling")

        assert payload["stages"] == [
            {"name": "docling", "status": "ok", "detail": "d"},
            {"name": "embed", "status": "ok", "detail": {"a": 3}},
        ]
        assert payload["errored"] == []
        assert (payload["corpus"], payload["enriched"]) == (1, 1)
        assert payload["bib_file"] == str(config.BIB_FILE_PATH)
        assert run.enrich_verdict(payload) == 0

    def test_events_arrive_in_the_order_the_run_prints_them(self, one_doc, monkeypatch):
        stub_enrich_stage(monkeypatch, "embed", ok("e"))
        found = []

        run.build_enrich(stages="embed", target="docker", on_event=found.append)

        assert found == [
            {"kind": "notice", "channel": "report", "text": "Target: docker"},
            {
                "kind": "notice",
                "channel": "report",
                "text": f"Corpus: 1 doc(s) from {config.BIB_FILE_PATH}",
            },
            {"kind": "stage", "name": "embed"},
            {"kind": "stage_result", "name": "embed", "status": "ok", "detail": "e"},
        ]

    def test_a_raising_stage_is_an_error_outcome_and_the_run_goes_on(self, one_doc, monkeypatch):
        def boom(docs, args):
            raise RuntimeError("stage exploded")

        stub_enrich_stage(monkeypatch, "docling", boom)
        stub_enrich_stage(monkeypatch, "embed", ok("e"))

        payload = run.build_enrich(stages="docling,embed")

        assert payload["stages"][0] == {
            "name": "docling",
            "status": "error",
            "detail": "RuntimeError: stage exploded",
        }
        assert payload["errored"] == ["docling"]
        assert run.enrich_verdict(payload) == 1

    def test_a_detail_holds_what_json_prints_for_it(self, one_doc, monkeypatch):
        stub_enrich_stage(monkeypatch, "embed", ok({"path": Path("x") / "y", "pair": (1, 2)}))

        payload = run.build_enrich(stages="embed")

        assert payload["stages"][0]["detail"] == {"path": str(Path("x") / "y"), "pair": [1, 2]}

    def test_each_stage_receives_the_run_options(self, one_doc, monkeypatch):
        seen = []
        stub_enrich_stage(
            monkeypatch, "embed", lambda docs, args: seen.append(args) or ok("e")(docs, args)
        )

        run.build_enrich(stages="embed", target="docker")

        assert (seen[0].target, seen[0].stages, seen[0].for_draft) == ("docker", "embed", None)

    def test_an_unknown_stage_is_reported_and_not_run(self, one_doc, monkeypatch, emitted):
        stub_enrich_stage(monkeypatch, "embed", ok("e"))

        payload = run.build_enrich(stages="retired-stage,embed", on_event=emitted.append)

        assert reported(emitted).startswith("WARNING: unknown stage(s) retired-stage -- known")
        assert [outcome["name"] for outcome in payload["stages"]] == ["embed"]

    def test_a_held_lock_is_refused_before_the_corpus_is_read(self, isolated_config, monkeypatch):
        def refuse(*_a, **_k):
            raise AlreadyRunning("another sync or pipeline run is already running")

        monkeypatch.setattr(run.runlock, "pipeline_lock", refuse)

        with pytest.raises(AlreadyRunning):
            run.build_enrich(stages="docling")

    def test_an_unsynced_project_is_refused_by_name(self, isolated_config):
        from chitragupta.core.corpus.ledger import NoLedger

        with pytest.raises(NoLedger) as caught:
            run.build_enrich(stages="docling")
        assert caught.value.exit_code == 1

    def test_the_summary_is_logged_file_only(self, one_doc, monkeypatch, caplog):
        stub_enrich_stage(monkeypatch, "docling", lambda d, a: {"status": "error", "detail": "x"})

        with caplog.at_level(logging.INFO, logger="chitragupta.enrich"):
            run.build_enrich(stages="docling")

        records = [(r.levelname, r.getMessage(), r.file_only) for r in caplog.records]
        assert records[-5:] == [
            ("INFO", "=== docling ===", True),
            ("WARNING", "[error] x", True),
            ("INFO", "=== Summary ===", True),
            ("INFO", "  docling    error", True),
            ("INFO", "1 stage(s) errored: docling", True),
        ]


class TestScopeRefusals:
    def test_scoping_a_whole_corpus_stage_raises_before_the_lock(
        self, isolated_config, cited_draft, monkeypatch
    ):
        monkeypatch.setattr(run.runlock, "pipeline_lock", None)

        with pytest.raises(_scope.ScopeRefused) as caught:
            run.build_enrich(stages="docling,embed", for_draft=str(cited_draft))

        assert caught.value.exit_code == _scope.EXIT_BAD_SCOPE == 3
        assert str(caught.value).startswith("--for-draft cannot scope embed: it builds")

    def test_a_scope_that_matches_nothing_raises_after_the_corpus_line(
        self, enrich_corpus_of_three, recorded_enrich_stages, tmp_path, emitted, caplog
    ):
        draft = tmp_path / "stale.md"
        draft.write_text("Nothing here is in the ledger [@gone2019].\n", encoding="utf-8")

        with pytest.raises(_scope.ScopeRefused) as caught:
            run.build_enrich(for_draft=str(draft), on_event=emitted.append)

        assert str(caught.value).startswith("nothing to enrich -- re-export")
        assert reported(emitted).startswith("Target: host\nCorpus: 0 of 3 doc(s)")
        assert caplog.records[-1].getMessage().startswith("  nothing to enrich")
        assert recorded_enrich_stages == {}

    def test_a_scope_narrows_the_corpus_the_stages_see(
        self, enrich_corpus_of_three, recorded_enrich_stages, cited_draft
    ):
        payload = run.build_enrich(for_draft=str(cited_draft))

        assert recorded_enrich_stages == {"docling": ["a2024", "c2026"]}
        assert (payload["corpus"], payload["enriched"]) == (3, 2)
        assert payload["for_draft"] == str(cited_draft)
