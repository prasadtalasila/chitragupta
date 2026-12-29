"""The `[enrich]` and `[discover]` settings, held to `core/config_enrich.py` by the same test."""

from chitragupta.core.settings.spec import Setting as S

_T = "enrich"
EMBEDDING_MODELS = (
    "sentence-transformers/all-MiniLM-L6-v2",
    "sentence-transformers/all-mpnet-base-v2",
    "sentence-transformers/multi-qa-mpnet-base-dot-v1",
)
RERANK_MODELS = ("cross-encoder/ms-marco-MiniLM-L6-v2",)
ENTAILMENT_MODELS = (
    "cross-encoder/nli-deberta-v3-small",
    "cross-encoder/nli-deberta-v3-base",
    "cross-encoder/nli-MiniLM2-L6-H768",
)


def _docling() -> tuple[S, ...]:
    return (
        S(_T, "docling_images", "DOCLING_IMAGES", "bool", False, "Keep figure images"),
        S(
            _T,
            "docling_image_scale",
            "DOCLING_IMAGE_SCALE",
            "float",
            2.0,
            "Resolution of kept figure images",
        ),
        S(
            _T,
            "docling_formulas",
            "DOCLING_FORMULAS",
            "bool",
            False,
            "Decode formulas in the enrichment parse",
        ),
    )


def _topics() -> tuple[S, ...]:
    return (
        S(
            _T,
            "seed_topic_min_similarity",
            "SEED_TOPIC_MIN_SIMILARITY",
            "float",
            0.15,
            "Weakest match a seed topic ranks",
        ),
        S(
            _T,
            "seed_topic_max_papers",
            "SEED_TOPIC_MAX_PAPERS",
            "int",
            25,
            "Most papers per seed topic",
        ),
        S(
            _T,
            "keywords_path",
            "KEYWORDS_PATH",
            "path",
            "keywords.toml",
            "Generated keyword file, under the content folder",
        ),
        S(_T, "keyword_top_n", "KEYWORD_TOP_N", "int", 40, "Keywords kept"),
        S(_T, "keyword_min_df", "KEYWORD_MIN_DF", "int", 2, "Fewest papers holding a keyword"),
        S(
            _T,
            "topic_exclude_author_names",
            "TOPIC_EXCLUDE_AUTHOR_NAMES",
            "bool",
            True,
            "Keep author names out of topic names",
        ),
        S(
            _T,
            "topic_min_cluster_size",
            "TOPIC_MIN_CLUSTER_SIZE",
            "int",
            3,
            "Fewest papers in a topic",
        ),
        S(
            _T,
            "topic_min_samples",
            "TOPIC_MIN_SAMPLES",
            "int",
            2,
            "Lower values leave fewer papers as outliers",
        ),
        S(_T, "topic_neighbors", "TOPIC_NEIGHBORS", "int", 5, "Neighbours used to cluster"),
        S(
            _T,
            "topic_distribution",
            "TOPIC_DISTRIBUTION",
            "bool",
            True,
            "Let a paper belong to several topics",
        ),
        S(
            _T,
            "topic_membership_ratio",
            "TOPIC_MEMBERSHIP_RATIO",
            "float",
            0.5,
            "Share of the strongest topic a paper needs to join another",
        ),
        S(
            _T,
            "topic_membership_max",
            "TOPIC_MEMBERSHIP_MAX",
            "int",
            8,
            "Most topics one paper joins",
        ),
        S(
            _T,
            "topic_converge_similarity",
            "TOPIC_CONVERGE_SIMILARITY",
            "float",
            0.45,
            "Similarity at which two topics are merged",
        ),
        S(
            _T,
            "topic_graph_p_value",
            "TOPIC_GRAPH_P_VALUE",
            "float",
            0.01,
            "Significance level for a topic graph edge",
        ),
        S(_T, "topic_graph_neighbors", "TOPIC_GRAPH_NEIGHBORS", "int", 5, "Edges kept per topic"),
    )


def _search() -> tuple[S, ...]:
    return (
        S(
            _T,
            "embedding_model",
            "EMBEDDING_MODEL",
            "model",
            EMBEDDING_MODELS[0],
            "Model that embeds passages",
            choices=EMBEDDING_MODELS,
        ),
        S(_T, "embed_top_k", "EMBED_TOP_K", "int", 5, "Passages returned", minimum=1),
        S(
            _T,
            "embed_max_passages_per_source",
            "EMBED_MAX_PASSAGES_PER_SOURCE",
            "int",
            3,
            "Most passages from one paper",
            minimum=1,
        ),
        S(
            _T,
            "embed_overfetch_multiplier",
            "EMBED_OVERFETCH_MULTIPLIER",
            "int",
            4,
            "How many times more are fetched before the cap",
            minimum=1,
        ),
        S(_T, "rerank", "RERANK", "bool", False, "Reorder passages with a second model"),
        S(
            _T,
            "rerank_model",
            "RERANK_MODEL",
            "model",
            RERANK_MODELS[0],
            "Model that reorders passages",
            choices=RERANK_MODELS,
        ),
        S(
            _T,
            "entailment_model",
            "ENTAILMENT_MODEL",
            "model",
            ENTAILMENT_MODELS[0],
            "Model that scores citation support",
            choices=ENTAILMENT_MODELS,
        ),
        S(
            _T,
            "support_premise_topk",
            "SUPPORT_PREMISE_TOPK",
            "int_or_off",
            None,
            'Most premises scored per citation, or "off"',
            minimum=1,
        ),
    )


SETTINGS = (
    S(
        "discover",
        "min_similarity",
        "DISCOVER_MIN_SIMILARITY",
        "float",
        0.35,
        "How close a topic must be to claim a phrase",
    ),
    *_docling(),
    *_topics(),
    *_search(),
)
