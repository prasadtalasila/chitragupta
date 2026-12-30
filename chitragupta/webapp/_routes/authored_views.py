"""The tier-4 routes the page offers, each posted only through its confirmation."""

from chitragupta.webapp._routes._write_view import WriteView, same


def _asks(path: str, leaf: str, label: str, *names: str) -> WriteView:
    return WriteView(path, leaf, label, same(*names), confirm=True)


AUTHORED = (
    _asks("/api/draft/dossier/init", "draft dossier init", "Create the dossier", "draft", "genre"),
    _asks(
        "/api/draft/dossier/init/outline",
        "draft dossier init",
        "Create the dossier and its outline",
        "draft",
        "genre",
    ),
    _asks(
        "/api/draft/dossier/points/settle",
        "draft dossier points",
        "Record your answer",
        "draft",
        "settle",
    ),
    _asks(
        "/api/draft/dossier/stage", "draft dossier stage", "Move the skeleton on", "draft", "stage"
    ),
    _asks(
        "/api/draft/dossier/init/skeleton",
        "draft dossier init",
        "Ask for a skeleton first",
        "draft",
        "genre",
    ),
    _asks(
        "/api/draft/dossier/rename-heading/apply",
        "draft dossier rename-heading",
        "Use the draft's heading",
        *("draft", "old", "new"),
    ),
    _asks(
        "/api/draft/dossier/drop-pick/apply",
        "draft dossier drop-pick",
        "Drop the pick",
        *("draft", "heading", "citekey", "digest"),
    ),
    _asks("/api/draft/dossier/skeleton", "draft dossier skeleton", "Write the outline", "draft"),
    _asks(
        "/api/draft/dossier/mark-revision",
        "draft dossier mark-revision",
        "Mark a revision",
        "draft",
        "label",
    ),
    _asks(
        "/api/draft/dossier/snapshot",
        "draft dossier snapshot",
        "Snapshot",
        *("draft", "label", "new_revision"),
    ),
    _asks("/api/draft/dossier/stamp", "draft dossier stamp", "Stamp", "draft"),
    _asks("/api/draft/dossier/apply-renames", "draft dossier apply-renames", "Apply", "draft"),
    WriteView(
        "/api/draft/dossier/prune/apply",
        "draft dossier prune",
        "Prune",
        {"draft": "draft", "citekeys": "citekey"},
        confirm=True,
    ),
    WriteView(
        "/api/draft/references",
        "draft references",
        "Write the references",
        {"draft": "input", "heading": "heading"},
        confirm=True,
    ),
    _asks(
        "/api/draft/dossier/set-language",
        "draft dossier set-language",
        "Set the language",
        "draft",
        "language",
    ),
    _asks(
        "/api/draft/dossier/acronyms-suggest/apply",
        "draft dossier acronyms-suggest",
        "Add the acronyms",
        "draft",
    ),
    _asks("/api/draft/dossier/restore/force", "draft dossier restore", "Restore", "archive"),
    _asks(
        "/api/draft/dossier/rollback/force",
        "draft dossier rollback",
        "Roll back",
        "draft",
        "version",
    ),
    _asks(
        "/api/draft/dossier/declare-author",
        "draft dossier declare-author",
        "Declare author",
        *("draft", "author", "at", "unrecorded"),
    ),
    _asks(
        "/api/draft/retrieve/search/log",
        "draft retrieve search",
        "Search and log",
        *("query", "log", "k", "chars", "unit", "collection", "y_prev", "origin", "section"),
    ),
    _asks(
        "/api/draft/retrieve/evidence/log",
        "draft retrieve evidence",
        "Read evidence and log",
        *("query", "citekey", "log", "chars", "windows", "origin"),
    ),
    _asks("/api/draft/spec/init", "draft spec init", "Start the book", "book", "title", "author"),
    _asks("/api/draft/spec/seed", "draft spec seed", "Seed the chapters", "book", "genre"),
    _asks("/api/review/agenda/accept", "review agenda", "Accept findings", "draft", "accept"),
    _asks(
        "/api/review/agenda/unaccept", "review agenda", "Un-accept findings", "draft", "unaccept"
    ),
    _asks(
        "/api/review/coverage/reject",
        "review coverage",
        "Reject the paper",
        "draft",
        "reject",
        "reason",
    ),
    _asks(
        "/api/review/coverage/unreject",
        "review coverage",
        "Unreject the paper",
        "draft",
        "unreject",
    ),
    _asks("/api/figure/sync/write", "figure sync", "Sync the figures", "paths"),
    _asks("/api/figure/new", "figure new", "Draw the figure", "figures_dir", "name", "layout"),
    _asks("/api/draft/spec/sign", "draft spec sign", "Sign the outline", "book", "by"),
    WriteView(
        "/api/draft/unit/accept",
        "draft unit accept",
        "Accept",
        {"book": "book", "unit": "unit", "sources": "source"},
        confirm=True,
    ),
    _asks("/api/draft/unit/accept-many", "draft unit accept-many", "Accept units", "book", "units"),
    _asks(
        "/api/draft/dossier/style/from",
        "draft dossier style",
        "Measure the style",
        "draft",
        "from_spec",
    ),
    _asks("/api/draft/style/fix", "draft style fix", "Fix", "draft", "id", "with_"),
    _asks(
        "/api/draft/style/dismiss",
        "draft style dismiss",
        "Dismiss",
        "draft",
        "id",
        "reason",
        "language",
    ),
    _asks("/api/draft/style/restore", "draft style restore", "Restore", "draft", "id"),
    _asks(
        "/api/draft/dossier/init/style",
        "draft dossier init",
        "Create the dossier with a learnt style",
        "draft",
        "genre",
        "style_from",
    ),
    WriteView(
        "/api/draft/dossier/init/draft",
        "draft dossier init",
        "Create the draft",
        {
            **same(
                "draft", "genre", "title", "topic", "style_from", "style_like", "figure_conventions"
            ),
            **same("skeleton"),
            "scope": "prepare",
            "sections": "prepare",
        },
        confirm=True,
    ),
    _asks(
        "/api/draft/dossier/figure-conventions",
        "draft dossier init",
        "Switch on figure conventions",
        "draft",
    ),
    _asks("/api/profile/card/copy", "profile card copy", "Copy to edit", "name", "new_name"),
    _asks("/api/profile/card/delete", "profile card delete", "Delete", "name"),
    _asks(
        "/api/review/reader/knows", "review reader", "Reader knows this", "draft", "card", "knows"
    ),
    _asks(
        "/api/review/reader/forgets",
        "review reader",
        "Take a known word off",
        *("draft", "card", "forgets"),
    ),
)
