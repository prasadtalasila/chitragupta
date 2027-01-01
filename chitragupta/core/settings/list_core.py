"""Every table but `[enrich]` and `[discover]`. tests/core/test_settings_list.py holds each entry
to what `core/config.py` reads.
"""

from chitragupta.core.settings.spec import Setting as S

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")


def _paths() -> tuple[S, ...]:
    return (
        S(
            "bib",
            "path",
            "BIB_FILE",
            "path",
            "papers/bibliography.bib",
            "Your BibTeX export, the only source of citekeys",
            guided=True,
        ),
        S(
            "content",
            "dir",
            "CONTENT_DIR",
            "content_dir",
            "content",
            "Where everything the pipeline writes is kept",
            guided=True,
        ),
        S(
            "author",
            "id",
            "AUTHOR_ID",
            "author_id",
            "person",
            "Your short name in the authorship report",
            guided=True,
        ),
        S(
            "style",
            "language",
            "STYLE_LANGUAGE",
            "text",
            "",
            "BCP-47 tag such as en-GB; empty means unset",
            guided=True,
        ),
        S(
            "style",
            "acronyms",
            "ACRONYMS",
            "path",
            "",
            "Your acronym vocabulary; empty means the shipped one",
        ),
        S(
            "style",
            "vale_config",
            "VALE_CONFIG",
            "path",
            "",
            "Vale configuration for the prose check; empty means the shipped one",
        ),
        S(
            "render",
            "csl",
            "CSL_STYLE",
            "path",
            "",
            "CSL citation style file; empty means the shipped IEEE style",
        ),
        S(
            "render",
            "collapse_citations",
            "RENDER_COLLAPSE_CITATIONS",
            "bool",
            True,
            "Collapse a run of citation numbers into a range",
        ),
    )


def _parser() -> tuple[S, ...]:
    table = "parser"
    return (
        S(
            table,
            "backend",
            "PARSER",
            "choice",
            "pdftotext",
            "How PDFs are read",
            choices=("pdftotext", "docling"),
            guided=True,
        ),
        S(table, "ocr", "PARSER_OCR", "bool", False, "Read scanned pages"),
        S(table, "formulas", "PARSER_FORMULAS", "bool", False, "Keep formulas (docling)"),
        S(table, "workers", "PARSER_WORKERS", "workers", 1, 'A positive whole number, or "auto"'),
        S(
            table,
            "start_method",
            "PARSER_START_METHOD",
            "choice",
            "auto",
            "How docling worker processes start",
            choices=("auto", "forkserver", "spawn"),
        ),
        S(
            table,
            "document_timeout",
            "PARSER_DOCUMENT_TIMEOUT",
            "seconds_or_off",
            None,
            'Seconds allowed for one document, or "off"',
        ),
        S(
            table,
            "stall_timeout",
            "PARSER_STALL_TIMEOUT",
            "seconds_or_off",
            1800.0,
            'Seconds with no document finishing before giving up, or "off"',
        ),
        S(
            table,
            "long_word_chars",
            "PARSE_LONG_WORD_CHARS",
            "int",
            20,
            "A word this long counts as fused",
        ),
        S(
            table,
            "long_word_ratio",
            "PARSE_LONG_WORD_RATIO",
            "float",
            0.01,
            "Share of fused words that marks a bad parse",
        ),
        S(table, "min_tokens", "PARSE_MIN_TOKENS", "int", 200, "Fewest words a parse may hold"),
    )


def _retrieval() -> tuple[S, ...]:
    table = "retrieval"
    return (
        S(
            table,
            "weight_title",
            "RETRIEVAL_WEIGHT_TITLE",
            "float",
            1.0,
            "Weight of a title match",
            minimum=0,
        ),
        S(
            table,
            "weight_abstract",
            "RETRIEVAL_WEIGHT_ABSTRACT",
            "float",
            1.0,
            "Weight of an abstract match",
            minimum=0,
        ),
        S(table, "k1", "RETRIEVAL_K1", "float", 1.5, "BM25 term saturation", minimum=0),
        S(table, "b", "RETRIEVAL_B", "float", 0.75, "BM25 length weighting", minimum=0, maximum=1),
        S(
            table,
            "acronym_expansion",
            "RETRIEVAL_ACRONYM_EXPANSION",
            "bool",
            True,
            "Also search the long form of an acronym",
        ),
        S(
            table,
            "spelling_correction",
            "RETRIEVAL_SPELLING_CORRECTION",
            "bool",
            False,
            "Correct misspelled query words",
        ),
        S(
            table,
            "max_passages_per_source",
            "MAX_PASSAGES_PER_SOURCE",
            "int",
            3,
            "Most passages returned from one paper",
            minimum=1,
        ),
        S(
            table,
            "min_passage_tokens",
            "MIN_PASSAGE_TOKENS",
            "int",
            20,
            "Shortest passage that is indexed",
            minimum=1,
        ),
    )


def _reports() -> tuple[S, ...]:
    return (
        S(
            "logging",
            "level",
            "LOGGING_LEVEL",
            "choice",
            "INFO",
            "How much is logged",
            choices=LOG_LEVELS,
        ),
        S(
            "provenance",
            "weak_score",
            "PROVENANCE_WEAK_SCORE",
            "float",
            0.20,
            'Below this a citation reads "no support found"',
        ),
        S(
            "provenance",
            "good_score",
            "PROVENANCE_GOOD_SCORE",
            "float",
            0.50,
            'At or above this a citation reads "supported"',
        ),
        S(
            "review",
            "check_count",
            "REVIEW_CHECK_COUNT",
            "int",
            5,
            "How many citations the Source cards mark to check",
            minimum=1,
        ),
        S(
            "webapp",
            "min_passage_chars",
            "WEBAPP_MIN_PASSAGE_CHARS",
            "int",
            60,
            "Shortest passage the webapp shows",
            minimum=0,
        ),
        S(
            "checks",
            "workers",
            "CHECKS_WORKERS",
            "int",
            3,
            "Processes the webapp runs its checks in",
            minimum=2,
        ),
        S(
            "checks",
            "slow_workers",
            "CHECKS_SLOW_WORKERS",
            "int",
            2,
            "How many of those a slow check may take",
            minimum=1,
        ),
    )


SETTINGS = (*_paths(), *_parser(), *_retrieval(), *_reports())
