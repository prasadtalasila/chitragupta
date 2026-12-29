"""Central configuration for the research pipeline: config.toml, each value overridable by an
environment variable of the same name.
"""

# Every setting is read as `config.NAME`, including those re-exported from config_load,
# config_enrich and config_path. The getters are config_load's own function objects, so they
# answer from what `config_load.load` read.

import importlib
import math
import os
import sys
from pathlib import Path

import chitragupta
from chitragupta.core import config_author, config_load

from chitragupta.core.config_load import (
    _get,
    _get_bool,
    _get_choice,
    _get_float,
    _get_int,
    _get_optional_float,
    _get_positive_int,
    _get_workers,
)

# The same directory in a git checkout, different once installed: PACKAGE_ROOT follows the code,
# PROJECT_ROOT the user's corpus, drafts and config.
PACKAGE_ROOT = Path(chitragupta.__file__).resolve().parent

PROJECT_MARKER = "config.toml"


def shipped(*parts: str) -> Path:
    """Resolved from the package, not the working directory."""
    return PACKAGE_ROOT.parent.joinpath(*parts)


def discover_project_root(
    cwd: "Path | None" = None, environ: "dict | None" = None
) -> "Path | None":
    """The project directory, or None. First hit wins: `CHITRAGUPTA_PROJECT` (relative to `cwd`),
    the nearest ancestor of `cwd` with a `config.toml`, then the directory above the package when it
    holds one (a git checkout).
    Not `CONFIG_PATH`: naming a config file must not move the whole data root.
    """
    environ = os.environ if environ is None else environ
    explicit = environ.get("CHITRAGUPTA_PROJECT")
    if explicit:
        # Resolved, or every derived path depends on a later cwd.
        return ((Path.cwd() if cwd is None else Path(cwd)) / explicit).resolve()
    start = (Path.cwd() if cwd is None else Path(cwd)).resolve()
    for candidate in (start, *start.parents):
        if (candidate / PROJECT_MARKER).is_file():
            return candidate
    beside_package = PACKAGE_ROOT.parent
    if (beside_package / PROJECT_MARKER).is_file():
        return beside_package
    return None


# The fallback makes the missing-config error name a recognisable path.
PROJECT_ROOT = discover_project_root() or PACKAGE_ROOT.parent
CONFIG_PATH = Path(os.environ.get("CONFIG_PATH", str(PROJECT_ROOT / PROJECT_MARKER)))
# Here, not at config_load's import, so `importlib.reload(config)` re-reads.
config_load.load(CONFIG_PATH, missing_ok=config_load.help_requested(sys.argv))

# An absolute override survives the join.
BIB_FILE_PATH = PROJECT_ROOT / _get("BIB_FILE", "bib", "path", default="papers/bibliography.bib")
CITATION_NETWORK_PATH = BIB_FILE_PATH.parent / "citation-network.gexf"

# Ignored since 7.0.0; kept so sync can say so once.
LEGACY_COLLECTIONS_FIELD = bool(_get("BIB_COLLECTIONS_FIELD", "bib", "collections_field"))

AUTHOR_ID = config_author.get_author_id("AUTHOR_ID", "author", "id", default="person")

CONTENT_DIR = PROJECT_ROOT / _get("CONTENT_DIR", "content", "dir", default="content")
PARSED_DIR = CONTENT_DIR / "parsed"
LEDGER_PATH = CONTENT_DIR / "ledger.sqlite"
# Mirrors each draft's path under DRAFTS_DIR.
REVIEW_DIR = CONTENT_DIR / "review"
DRAFTS_DIR = CONTENT_DIR / "drafts"
DOSSIERS_DIR = CONTENT_DIR / "dossiers"
# A book is a directory of drafts, so its own path is mirrored, not its parent's.
SPECS_DIR = CONTENT_DIR / "specs"
TLDR_DIR = CONTENT_DIR / "tldr"
QUERIES_DIR = CONTENT_DIR / "queries"
STYLE_DIR = CONTENT_DIR / "style"
# Each OLD_ path is read when the new place has none.
ACTIONS_PATH = STYLE_DIR / "actions.json"
OLD_ACTIONS_PATH = CONTENT_DIR / "actions.json"
STYLE_NOTES_DIR = STYLE_DIR / "citekeys"
OLD_STYLE_NOTES_DIR = CONTENT_DIR / "style-notes"
PREFERENCES_PATH = STYLE_DIR / "preferences.json"
READER_CARDS_DIR = CONTENT_DIR / "profiles" / "readers" / "cards"
RETRIEVAL_INDEX_PATH = CONTENT_DIR / "retrieval_index.json"


def _get_field_weight(field: str) -> float:
    """Rejected rather than coerced: a negative or infinite weight gives a ranking nobody can
    explain.
    """
    weight = _get_float(
        f"RETRIEVAL_WEIGHT_{field.upper()}", "retrieval", f"weight_{field}", default=1.0
    )
    if not 0.0 <= weight < math.inf:
        raise config_load.ConfigValueError(
            f"[retrieval].weight_{field} must be a finite number at least 0, not {weight!r}. "
            "1.0 leaves ranking exactly as it is."
        )
    return weight


# Built from the field tuple so a field cannot lack a weight.
RETRIEVAL_FIELD_WEIGHTS = {field: _get_field_weight(field) for field in ("title", "abstract")}


def _get_bm25_constant(key: str, default: float, upper: float) -> float:
    """Rejected rather than coerced: `k1` below 0 inverts saturation, a non-finite value makes every
    score `nan`, and `b` outside [0, 1] can flip the denominator's sign for a short document.
    """
    value = _get_float(f"RETRIEVAL_{key.upper()}", "retrieval", key, default=default)
    if not (math.isfinite(value) and 0.0 <= value <= upper):
        allowed = "at least 0" if upper == math.inf else f"between 0 and {upper:g}"
        raise config_load.ConfigValueError(
            f"[retrieval].{key} must be a finite number {allowed}, not {value!r}. "
            f"{default} is what this project ships, and what #788's sweep examined."
        )
    return value


# Shared with the passage scorer; defaults measured in docs/RETRIEVAL.md.
RETRIEVAL_K1 = _get_bm25_constant("k1", 1.5, math.inf)
RETRIEVAL_B = _get_bm25_constant("b", 0.75, 1.0)

# A switch, not a weight. It expands `[style].acronyms` over the vendored floor.
ACRONYM_EXPANSION = _get_bool(
    "RETRIEVAL_ACRONYM_EXPANSION", "retrieval", "acronym_expansion", default=True
)
# Off: it moves existing drafts' rankings.
SPELLING_CORRECTION = _get_bool(
    "RETRIEVAL_SPELLING_CORRECTION", "retrieval", "spelling_correction", default=False
)
# A separate file: invalidated by the passage sidecar, not the parsed .txt.
RETRIEVAL_PASSAGE_INDEX_PATH = CONTENT_DIR / "retrieval_passage_index.json"
OVERLAP_DIR = CONTENT_DIR / "overlap"
# Hand-edited; absent means no suppressions.
VERBATIM_ALLOWLIST_PATH = CONTENT_DIR / "verbatim_allowlist.toml"
# Versioned with the project, unlike the allowlist.
STYLE_EXCEPTIONS_PATH = STYLE_DIR / "style_exceptions.toml"
OLD_STYLE_EXCEPTIONS_PATH = CONTENT_DIR / "style_exceptions.toml"
# Its own file, so locking does not force the ledger's commit points into one transaction.
PIPELINE_LOCK_PATH = CONTENT_DIR / "pipeline.lock.db"

# Folded to its spelling at load: callers compare to "docling" by string.
PARSER_BACKENDS = ("pdftotext", "docling")
PARSER = _get_choice("PARSER", "parser", "backend", default="pdftotext", choices=PARSER_BACKENDS)
# Off: OCR costs 2-5x and mostly recovers publisher furniture and captions.
PARSER_OCR = _get_bool("PARSER_OCR", "parser", "ocr", default=False)
# Separate from [enrich].docling_formulas: the two parses are independent layers. With it off, a
# formula is absent from the only text retrieval indexes.
PARSER_FORMULAS = _get_bool("PARSER_FORMULAS", "parser", "formulas", default=False)


# 1 is serial, no pool.
PARSER_WORKERS = _get_workers("PARSER_WORKERS", "parser", "workers", default=1)


# Used only for docling with workers > 1. Plain "fork" is refused: see pdf_text.start_method.
PARSER_START_METHODS = ("auto", "forkserver", "spawn")
PARSER_START_METHOD = _get_choice(
    "PARSER_START_METHOD", "parser", "start_method", default="auto", choices=PARSER_START_METHODS
)

# Off: a safe value must clear the slowest legitimate document.
PARSER_DOCUMENT_TIMEOUT = _get_optional_float(
    "PARSER_DOCUMENT_TIMEOUT", "parser", "document_timeout"
)

# Give up when *no* document completes for this long: silence separates a hung worker from a slow
# document. Affected documents are retried.
PARSER_STALL_TIMEOUT = _get_optional_float(
    "PARSER_STALL_TIMEOUT", "parser", "stall_timeout", default=1800.0
)

# Too many fused long words means the extractor merged words.
PARSE_LONG_WORD_CHARS = _get_int("PARSE_LONG_WORD_CHARS", "parser", "long_word_chars", default=20)
PARSE_LONG_WORD_RATIO = _get_float(
    "PARSE_LONG_WORD_RATIO", "parser", "long_word_ratio", default=0.01
)
PARSE_MIN_TOKENS = _get_int("PARSE_MIN_TOKENS", "parser", "min_tokens", default=200)


LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
LOGGING_LEVEL = _get_choice("LOGGING_LEVEL", "logging", "level", default="INFO", choices=LOG_LEVELS)
# An env var only, so a subprocess test can redirect it.
LOGS_DIR = Path(os.environ.get("LOGS_DIR", str(PROJECT_ROOT / "logs")))

# They order reading and are not a verdict: below WEAK means "go look", never "wrong".
PROVENANCE_WEAK_SCORE = _get_float(
    "PROVENANCE_WEAK_SCORE", "provenance", "weak_score", default=0.20
)
PROVENANCE_GOOD_SCORE = _get_float(
    "PROVENANCE_GOOD_SCORE", "provenance", "good_score", default=0.50
)
# A rank, since support has no bands.
REVIEW_CHECK_COUNT = _get_positive_int("REVIEW_CHECK_COUNT", "review", "check_count", default=5)

DOCLING_DIR = CONTENT_DIR / "docling"
DOCLING_CACHE_PATH = CONTENT_DIR / "docling_cache.json"
CHROMA_DIR = CONTENT_DIR / "chroma"

TOPICS_PATH = CONTENT_DIR / "topics.json"
TOPIC_EMBED_CACHE_PATH = CONTENT_DIR / "topic_embed_cache.json"

# The first is hand-written, the second generated; neither need exist.
SEED_TOPICS_PATH = CONTENT_DIR / "seed_topics.toml"
TOPIC_SEEDS_PATH = CONTENT_DIR / "topic_seeds.json"
# Regenerated each run, never hand-edited: promote a keeper into seed_topics.toml.
KEYWORDS_PATH = CONTENT_DIR / _get(
    "KEYWORDS_PATH", "enrich", "keywords_path", default="keywords.toml"
)
TOPIC_SET_PATH = CONTENT_DIR / "topic_set.json"
TOPIC_GRAPH_PATH = CONTENT_DIR / "topic_graph.json"
RENDERED_DIR = CONTENT_DIR / "rendered"

# Vendored so rendering needs no network and cannot silently renumber a reviewed draft.
_CSL_STYLE = _get("CSL_STYLE", "render", "csl", default="")
CSL_STYLE_PATH = (PROJECT_ROOT / _CSL_STYLE) if _CSL_STYLE else shipped("assets", "csl", "ieee.csl")

# Vendored: a check whose rules differ per clone is not a check.
_VALE_CONFIG = _get("VALE_CONFIG", "style", "vale_config", default="")
SHIPPED_VALE_CONFIG_PATH = shipped("assets", "vale", "vale.ini")
VALE_CONFIG_PATH = (PROJECT_ROOT / _VALE_CONFIG) if _VALE_CONFIG else SHIPPED_VALE_CONFIG_PATH

# A fallback, never an override: the dossier's scope.md wins.
STYLE_LANGUAGE = _get("STYLE_LANGUAGE", "style", "language", default="")
# Upstream ieee.csl does not collapse, so render_output patches a temp copy.
RENDER_COLLAPSE_CITATIONS = _get_bool(
    "RENDER_COLLAPSE_CITATIONS", "render", "collapse_citations", default=True
)

# Always merged over the vendored floor, never a replacement.
ACRONYMS_DEFAULT_PATH = shipped("assets", "style", "acronyms.toml")
STYLE_CONFLICTS_PATH = shipped("assets", "style", "style-conflicts.toml")
SAMPLE_CARDS_DIR = shipped("assets", "profiles", "readers", "cards")
_ACRONYMS = _get("ACRONYMS", "style", "acronyms", default="")
ACRONYMS_PATH = (PROJECT_ROOT / _ACRONYMS) if _ACRONYMS else ACRONYMS_DEFAULT_PATH


MAX_PASSAGES_PER_SOURCE = _get_positive_int(
    "MAX_PASSAGES_PER_SOURCE",
    "retrieval",
    "max_passages_per_source",
    default=3,
)

# No over-fetch multiplier, unlike Chroma's: BM25 ranks every passage.
# Shorter passages are not indexed: BM25 rewards a short dense match, so a heading or bibliography
# line would outrank real paragraphs.
MIN_PASSAGE_TOKENS = _get_positive_int(
    "MIN_PASSAGE_TOKENS",
    "retrieval",
    "min_passage_tokens",
    default=20,
)


# A display floor only: the parse, the ledger and retrieval never read it.
WEBAPP_MIN_PASSAGE_CHARS = _get_int(
    "WEBAPP_MIN_PASSAGE_CHARS", "webapp", "min_passage_chars", default=60
)
if WEBAPP_MIN_PASSAGE_CHARS < 0:
    raise config_load.ConfigValueError(
        "webapp/min_passage_chars (or WEBAPP_MIN_PASSAGE_CHARS) must be a whole number >= 0,"
        f" not {WEBAPP_MIN_PASSAGE_CHARS!r}."
    )


def content_paths() -> dict[str, Path]:
    """Each path constant under `CONTENT_DIR`, by name, as its place there. The tests' sandbox moves
    every one of these, so a new constant needs no line of its own there.
    """
    return {
        name: value.relative_to(CONTENT_DIR)
        for name, value in globals().items()
        if isinstance(value, Path) and value.is_relative_to(CONTENT_DIR)
    }


# Reloaded with this module, or a re-import would return values from the first load.
if "chitragupta.core.config_enrich" in sys.modules:
    importlib.reload(sys.modules["chitragupta.core.config_enrich"])

# pylint: disable=unused-import,wrong-import-position
from chitragupta.core.config_enrich import (  # noqa: F401,E402
    DOCLING_IMAGES,
    DOCLING_IMAGE_SCALE,
    DOCLING_FORMULAS,
    SEED_TOPIC_MIN_SIMILARITY,
    SEED_TOPIC_MAX_PAPERS,
    KEYWORD_TOP_N,
    KEYWORD_MIN_DF,
    TOPIC_EXCLUDE_AUTHOR_NAMES,
    TOPIC_MIN_CLUSTER_SIZE,
    TOPIC_MIN_SAMPLES,
    TOPIC_NEIGHBORS,
    TOPIC_DISTRIBUTION,
    TOPIC_MEMBERSHIP_RATIO,
    TOPIC_MEMBERSHIP_MAX,
    TOPIC_CONVERGE_SIMILARITY,
    TOPIC_GRAPH_P_VALUE,
    TOPIC_GRAPH_NEIGHBORS,
    DISCOVER_MIN_SIMILARITY,
    EMBEDDING_MODEL,
    EMBED_TOP_K,
    EMBED_MAX_PASSAGES_PER_SOURCE,
    EMBED_OVERFETCH_MULTIPLIER,
    RERANK,
    RERANK_MODEL,
    ENTAILMENT_MODEL,
    SUPPORT_PREMISE_TOPK,
)

# pylint: enable=unused-import,wrong-import-position


# config_path reads `config.CONTENT_DIR` live, so the `isolated_config` fixture's patch reaches it.

# pylint: disable=unused-import,wrong-import-position
from chitragupta.core.config_path import (  # noqa: F401,E402
    OutsideContentDir,
    confined_path,
    mirrored_dir,
    require_inside_content,
    resolves_inside,
)

# pylint: enable=unused-import,wrong-import-position
