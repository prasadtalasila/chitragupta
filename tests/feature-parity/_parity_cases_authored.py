from _parity_cases import Case
from _parity_project import (
    BOOK,
    FIGURES,
    OVERVIEW,
    PAPER,
    STALE,
    SURVEY,
    SYNC,
    UNSIGNED,
)

FRESH = "content/drafts/fresh.md"
NEW_DRAFT = "content/drafts/created.md"
NEW_BOOK = "content/drafts/new-book"
PAPERS = f"{OVERVIEW},{SYNC}"
SUMMARY = "Twins are kept in step with the asset by pushed state."
OUTLINE = "# Twin Basics\n\n- solutions: none\n\n## Part One {#part-one}\n\n### Chapter One {#ch-one}\n\n#### A section {#sec-one}\n"
NOTE = "Short declarative sentences; one claim each."


def _post(row, path, request, *argv, **extra):
    return Case(row=row, method="POST", path=f"/api/{path}", request=request, argv=argv, **extra)


def _dossier(row, path, request, verb, *rest, **extra):
    return _post(row, f"draft/dossier/{path}", request, "draft", "dossier", verb, *rest, **extra)


CASES = (
    _dossier(
        11,
        "init",
        {"draft": FRESH, "genre": "survey"},
        "init",
        FRESH,
        "--genre",
        "survey",
        setup="fresh",
    ),
    _dossier(
        12,
        "init/outline",
        {"draft": FRESH, "genre": "survey"},
        *("init", FRESH, "--genre", "survey", "--outline"),
        setup="fresh",
    ),
    _dossier(
        103,
        "init/style",
        {"draft": FRESH, "genre": "survey", "style_from": PAPERS},
        *("init", FRESH, "--genre", "survey", "--style-from", PAPERS),
        setup="fresh",
        vale=True,
    ),
    _dossier(
        113,
        "init/draft",
        {"draft": NEW_DRAFT, "genre": "survey", "title": "A New Survey", "topic": "twins"},
        *("init", NEW_DRAFT, "--genre", "survey", "--title", "A New Survey", "--topic", "twins"),
    ),
    _dossier(
        11,
        "figure-conventions",
        {"draft": SURVEY},
        *("init", SURVEY, "--genre", "survey", "--figure-conventions"),
    ),
    _dossier(
        14,
        "mark-revision",
        {"draft": SURVEY, "label": "edited"},
        "mark-revision",
        SURVEY,
        "--label",
        "edited",
    ),
    _dossier(
        16,
        "snapshot",
        {"draft": SURVEY, "label": "before"},
        "snapshot",
        SURVEY,
        "--label",
        "before",
    ),
    _dossier(18, "stamp", {"draft": SURVEY}, "stamp", SURVEY),
    _dossier(98, "skeleton", {"draft": PAPER}, "skeleton", PAPER),
    _dossier(15, "apply-renames", {"draft": SURVEY}, "apply-renames", SURVEY),
    _dossier(22, "prune/apply", {"draft": SURVEY}, "prune", SURVEY, "--apply"),
    _dossier(
        25, "set-language", {"draft": SURVEY, "language": "en-GB"}, "set-language", SURVEY, "en-GB"
    ),
    _dossier(
        27, "acronyms-suggest/apply", {"draft": SURVEY}, "acronyms-suggest", SURVEY, "--apply"
    ),
    _dossier(
        100,
        "style/from",
        {"draft": SURVEY, "from_spec": PAPERS},
        *("style", SURVEY, "--from", PAPERS),
        vale=True,
    ),
    _dossier(
        32,
        "restore/force",
        {"archive": "{archive}"},
        "restore",
        "{archive}",
        "--force",
        setup="export",
    ),
    _dossier(
        112,
        "rollback/force",
        {"draft": SURVEY, "version": "{version}"},
        "rollback",
        SURVEY,
        "{version}",
        "--force",
        setup="snapshot",
        differs="rollback",
    ),
    _dossier(
        136,
        "declare-author",
        {"draft": SURVEY, "author": "agents"},
        *("declare-author", SURVEY, "--author", "agents"),
    ),
    _dossier(
        136,
        "declare-author",
        {"draft": SURVEY, "author": "ben", "at": "{version}"},
        *("declare-author", SURVEY, "--author", "ben", "--at", "{version}"),
        setup="held",
    ),
    _dossier(
        136,
        "declare-author",
        {"draft": SURVEY, "author": "ben", "unrecorded": True},
        *("declare-author", SURVEY, "--author", "ben", "--unrecorded"),
        setup="snapshot",
    ),
    _post(37, "draft/references", {"draft": SURVEY}, "draft", "references", SURVEY),
    _post(
        41,
        "draft/spec/init",
        {"book": NEW_BOOK, "title": "Fresh"},
        "draft",
        "spec",
        "init",
        NEW_BOOK,
        "--title",
        "Fresh",
    ),
    _post(
        43,
        "draft/spec/sign",
        {"book": UNSIGNED, "by": "Ada"},
        "draft",
        "spec",
        "sign",
        UNSIGNED,
        "--by",
        "Ada",
    ),
    _post(
        130,
        "draft/spec/write",
        {"book": BOOK, "text": OUTLINE},
        "draft",
        "spec",
        "write",
        BOOK,
        stdin=OUTLINE,
    ),
    _post(
        47,
        "draft/spec/seed",
        {"book": BOOK, "genre": "textbook-chapter"},
        *("draft", "spec", "seed", BOOK, "--genre", "textbook-chapter"),
    ),
    _post(
        49,
        "draft/unit/accept",
        {"book": BOOK, "unit": "ch-staleness", "sources": [SYNC]},
        *("draft", "unit", "accept", BOOK, "ch-staleness", "--source", SYNC),
    ),
    _post(
        131,
        "draft/unit/accept-many",
        {"book": BOOK, "units": ["ch-staleness"]},
        *("draft", "unit", "accept-many", BOOK, "ch-staleness"),
    ),
    _post(
        34,
        "draft/retrieve/search/log",
        {"query": "drift", "log": SURVEY},
        *("draft", "retrieve", "search", "drift", "--log", SURVEY),
    ),
    _post(
        36,
        "draft/retrieve/evidence/log",
        {"query": "drift", "citekey": SYNC, "log": SURVEY},
        *("draft", "retrieve", "evidence", "drift", "--citekey", SYNC, "--log", SURVEY),
    ),
    _post(
        56,
        "draft/tldr/write",
        {"citekey": SYNC, "summary": SUMMARY},
        "draft",
        "tldr",
        "write",
        SYNC,
        stdin=SUMMARY,
    ),
    _post(
        101,
        "draft/style-notes/write",
        {"citekey": SYNC, "note": NOTE},
        "draft",
        "style-notes",
        "write",
        SYNC,
        stdin=NOTE,
    ),
    _post(
        115,
        "draft/style/fix",
        {"draft": FRESH, "id": "{occurrence}"},
        *("draft", "style", "fix", FRESH, "{occurrence}"),
        setup="styled",
        differs="snapshotted",
        vale=True,
    ),
    _post(
        116,
        "draft/style/dismiss",
        {"draft": FRESH, "id": "{occurrence}", "reason": "kept on purpose"},
        *("draft", "style", "dismiss", FRESH, "{occurrence}", "--reason", "kept on purpose"),
        setup="styled",
        vale=True,
    ),
    _post(
        117,
        "draft/style/restore",
        {"draft": FRESH, "id": "{occurrence}"},
        *("draft", "style", "restore", FRESH, "{occurrence}"),
        setup="dismissed",
        vale=True,
    ),
    _post(
        83,
        "review/agenda/accept",
        {"draft": SURVEY, "accept": ["{finding}"]},
        *("review", "agenda", SURVEY, "--accept", "{finding}"),
        setup="agenda",
    ),
    _post(
        123,
        "review/agenda/unaccept",
        {"draft": SURVEY, "unaccept": ["{finding}"]},
        *("review", "agenda", SURVEY, "--unaccept", "{finding}"),
        setup="accepted",
    ),
    _post(
        126,
        "review/coverage/reject",
        {"draft": SURVEY, "reject": "{candidate}", "reason": "off topic"},
        *("review", "coverage", SURVEY, "--reject", "{candidate}", "--reason", "off topic"),
        setup="covered",
    ),
    _post(
        127,
        "review/coverage/unreject",
        {"draft": SURVEY, "unreject": "{candidate}"},
        *("review", "coverage", SURVEY, "--unreject", "{candidate}"),
        setup="card_rejected",
    ),
    _post(91, "figure/sync/write", {"paths": [STALE]}, "figure", "sync", STALE),
    _post(
        93,
        "figure/new",
        {"figures_dir": FIGURES, "name": "drawn", "layout": "pipeline"},
        *("figure", "new", FIGURES, "drawn", "--layout", "pipeline"),
    ),
)
