"""Per verb, the options that select no row in `rows.py`: they change what is printed, or where a
row's write lands, never whether it writes.
"""

_FORMATS_ONLY = "agenda authorship digest figure provenance quotation support union".split()

DISPLAY: dict[str, frozenset[str]] = {
    verb: frozenset(names.split())
    for verb, names in {
        "corpus citations": "filters find missing influential fields paper sort desc"
        " around direction min_cited_by min_cites limit",
        "corpus discover": "paper why groups compare hops clusters inflation path family k origins"
        " min_papers around steps limit",
        "corpus ledger": "list_all status citekey collection collections find field author sort"
        " desc grouped limit",
        "corpus topics": "topic",
        "draft book assemble": "author pdf style verbatim",
        "draft carry": "section blocks after before end on_clash on_ref on_left_ref"
        " on_duplicate_figure on_math_conflict refs",
        "draft diff": "against",
        "draft dossier brief": "section check",
        "draft dossier check-evidence": "score",
        "draft dossier declare-author": "author at unrecorded",
        "review activity": "since draft stale limit",
        "review results": "aid",
        "draft dossier upkeep": "job",
        "draft dossier discover": "paper title draft contested topic topics verdict group_by limit",
        "draft dossier export": "out with_rendered at",
        "draft dossier init": "genre figure_conventions topic prepare",
        "draft dossier mark-revision": "label",
        "draft dossier outline": "check",
        "draft dossier pick": "heading citekey passage digest",
        "draft dossier drop-pick": "heading citekey digest",
        "draft dossier rename-heading": "old new",
        "draft dossier prune": "citekeys",
        "draft dossier sections": "citekeys",
        "draft dossier snapshot": "label new_revision",
        "draft dossier status": "all_dossiers steps",
        "draft dossier style": "check",
        "draft evidence": "output_format output_dir",
        "draft figures": "draft section",
        "draft paper": "passage context page at words",
        "draft actions save": "instruction",
        "draft query run": "semantic collection k prompt words",
        "draft query list": "find",
        "draft query show": "copy",
        "draft query summary": "words",
        "draft query send": "draft heading passages",
        "draft references": "heading",
        "draft registry index": "idx",
        "draft render": "output_format documentclass fontsize papersize margin csl output_dir "
        "fragment index_terms omit_solutions collapse_citations",
        "draft retrieve evidence": "citekey chars windows origin",
        "draft retrieve search": "k chars unit collection y_prev origin section",
        "draft spec init": "title author",
        "draft spec seed": "genre",
        "draft spec show": "unit text",
        "draft spec write": "base",
        "draft spec status": "pipeline all_books",
        "draft spec sign": "by",
        "draft style": "language dismissed",
        "draft style fix": "with_",
        "draft style dismiss": "reason language",
        "draft tokens mark": "skill",
        "draft tokens show": "draft by",
        "draft unit accept": "sources",
        "draft unit contract": "sources",
        "enrich": "target stages for_draft",
        "figure check": "page width layout",
        "figure look": "output_dir",
        "figure new": "layout",
        **{f"review {leaf}": "formats" for leaf in _FORMATS_ONLY},
        "review coverage": "queries k formats section reason",
        "review feedback": "ground",
        "review provenance": "line formats recheck",
        "review reader": "card alone brief formats",
        "review synthesis": "unit formats",
        "review uncited": "genre line formats",
        "review uncited-cards": "genre",
        "review verbatim overlap": "n",
        "review verbatim recheck": "baseline",
        "review verbatim scan": "min_run gap limit formats lexical line",
    }.items()
}
