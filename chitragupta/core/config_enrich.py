"""The `[enrich]` and `[discover]` settings, re-exported by `config.py`.

Imports only `config_load`, never `config`, so there is no cycle. Nothing here needs the `enrich`
extra.
"""

from chitragupta.core.config_load import (
    _get,
    _get_bool,
    _get_float,
    _get_int,
    _get_optional_positive_int,
    _get_positive_int,
)

# Changing it invalidates the whole Docling cache.
DOCLING_IMAGES = _get_bool("DOCLING_IMAGES", "enrich", "docling_images", default=False)

# Not clamped: crops render one at a time, so a high scale costs CPU, not RAM.
DOCLING_IMAGE_SCALE = _get_float(
    "DOCLING_IMAGE_SCALE", "enrich", "docling_image_scale", default=2.0
)

# Changing it invalidates the Docling cache.
DOCLING_FORMULAS = _get_bool("DOCLING_FORMULAS", "enrich", "docling_formulas", default=False)

# Not a gate: it only discards matches too weak to rank. Selection is SEED_TOPIC_MAX_PAPERS,
# because every phrase has its own score scale and no absolute cutoff serves them all.
SEED_TOPIC_MIN_SIMILARITY = _get_float(
    "SEED_TOPIC_MIN_SIMILARITY",
    "enrich",
    "seed_topic_min_similarity",
    default=0.15,
)

# The actual selection rule, ranked per phrase.
SEED_TOPIC_MAX_PAPERS = _get_int(
    "SEED_TOPIC_MAX_PAPERS",
    "enrich",
    "seed_topic_max_papers",
    default=25,
)

KEYWORD_TOP_N = _get_int("KEYWORD_TOP_N", "enrich", "keyword_top_n", default=40)

KEYWORD_MIN_DF = _get_int("KEYWORD_MIN_DF", "enrich", "keyword_min_df", default=2)

# From topic *names* only, never from clustering. It also drops surnames that are English words
# (black, brown, park, wood).
TOPIC_EXCLUDE_AUTHOR_NAMES = _get_bool(
    "TOPIC_EXCLUDE_AUTHOR_NAMES",
    "enrich",
    "topic_exclude_author_names",
    default=True,
)

# Clamped for a small corpus at the point of use: UMAP fails when n_neighbors >= n_samples.
TOPIC_MIN_CLUSTER_SIZE = _get_int(
    "TOPIC_MIN_CLUSTER_SIZE",
    "enrich",
    "topic_min_cluster_size",
    default=3,
)

# Lower than min_cluster_size leaves fewer documents as outliers.
TOPIC_MIN_SAMPLES = _get_int(
    "TOPIC_MIN_SAMPLES",
    "enrich",
    "topic_min_samples",
    default=2,
)

TOPIC_NEIGHBORS = _get_int(
    "TOPIC_NEIGHBORS",
    "enrich",
    "topic_neighbors",
    default=5,
)

# Cosine to each topic's centroid; HDBSCAN soft clustering is nearly binary (`MEMBERSHIP_MECHANISM`
# in core/corpus/enrich/topic_model.py).
TOPIC_DISTRIBUTION = _get_bool(
    "TOPIC_DISTRIBUTION",
    "enrich",
    "topic_distribution",
    default=True,
)

# Relative to the document's own strongest topic: weights sum to about 1 over all topics, so an
# absolute floor would keep nearly everything.
TOPIC_MEMBERSHIP_RATIO = _get_float(
    "TOPIC_MEMBERSHIP_RATIO",
    "enrich",
    "topic_membership_ratio",
    default=0.5,
)

# High enough that the ratio, not the cap, decides membership.
TOPIC_MEMBERSHIP_MAX = _get_int(
    "TOPIC_MEMBERSHIP_MAX",
    "enrich",
    "topic_membership_max",
    default=8,
)

# Higher than the seed report's floor: being wrong here merges topics a reader expected apart.
TOPIC_CONVERGE_SIMILARITY = _get_float(
    "TOPIC_CONVERGE_SIMILARITY",
    "enrich",
    "topic_converge_similarity",
    default=0.45,
)

# A significance level, not a Jaccard cutoff: it refuses edges two large topics would get merely
# for being large.
TOPIC_GRAPH_P_VALUE = _get_float(
    "TOPIC_GRAPH_P_VALUE",
    "enrich",
    "topic_graph_p_value",
    default=0.01,
)

# Mutual top-k: a global floor floods dense regions or starves sparse ones.
TOPIC_GRAPH_NEIGHBORS = _get_int(
    "TOPIC_GRAPH_NEIGHBORS",
    "enrich",
    "topic_graph_neighbors",
    default=5,
)

# Gates only semantic evidence, on the discover ladder's hybrid rung. Not measured.
DISCOVER_MIN_SIMILARITY = _get_float(
    "DISCOVER_MIN_SIMILARITY",
    "discover",
    "min_similarity",
    default=0.35,
)

EMBEDDING_MODEL = _get(
    "EMBEDDING_MODEL",
    "enrich",
    "embedding_model",
    default="sentence-transformers/all-MiniLM-L6-v2",
)

# Over-fetch k * MULTIPLIER -> [rerank] -> cap per citekey -> keep k. A multiplier of 1 leaves the
# cap nothing to promote from.

# A default, not a ceiling: callers and --k may pass `k`.
EMBED_TOP_K = _get_positive_int("EMBED_TOP_K", "enrich", "embed_top_k", default=5)

EMBED_MAX_PASSAGES_PER_SOURCE = _get_positive_int(
    "EMBED_MAX_PASSAGES_PER_SOURCE",
    "enrich",
    "embed_max_passages_per_source",
    default=3,
)

# A multiple of k, not of collection size, so the fetch stays bounded.
EMBED_OVERFETCH_MULTIPLIER = _get_positive_int(
    "EMBED_OVERFETCH_MULTIPLIER",
    "enrich",
    "embed_overfetch_multiplier",
    default=4,
)

# Off by measurement: recall@5 is unchanged at several times the cost.
RERANK = _get_bool("RERANK", "enrich", "rerank", default=False)

# A cross-encoder, so the bi-encoder prefix warning on EMBEDDING_MODEL does not apply.
RERANK_MODEL = _get(
    "RERANK_MODEL",
    "enrich",
    "rerank_model",
    default="cross-encoder/ms-marco-MiniLM-L6-v2",
)

ENTAILMENT_MODEL = _get(
    "ENTAILMENT_MODEL",
    "enrich",
    "entailment_model",
    default="cross-encoder/nli-deberta-v3-small",
)

# None means every premise. A cap was measured harmful: it turns well-supported claims into false
# alarms (`claim_support._ranked`).
SUPPORT_PREMISE_TOPK = _get_optional_positive_int(
    "SUPPORT_PREMISE_TOPK", "enrich", "support_premise_topk"
)
