"""Every layer's one-line help, and its verbs', in one table. Data only, standard library only:
`chitragupta --help` prints it without importing a layer, which fails without the enrich extra.
"""

# `{name: (one_line, {verb: help})}`; its order is the order printed.
HELP: dict[str, tuple[str, dict[str, str]]] = {
    "corpus": (
        "bring the ledger up to date, or read what it recorded",
        {
            "sync": "bib file -> ledger -> PDF text: the deterministic corpus run",
            "ledger": "read-only view of what that run recorded -- takes no lock",
            "topics": "read-only view of which papers each seed topic matched -- takes no lock",
            "discover": (
                "resolve a phrase to a topic and walk its papers and neighbours -- takes no lock"
            ),
            "citations": (
                "read-only view of the papers your corpus cites and is cited by -- takes no lock"
            ),
            "pdf": "where one paper's PDF is, or why there is none",
        },
    ),
    "draft": (
        "work on one draft -- gate it, cite it, render it",
        {
            "gate": "verify every citekey in a draft against the ledger",
            "dossier": (
                "the working state behind a draft: create it, inspect it, back it up, restore it"
            ),
            "retrieve": "BM25 retrieval over the synced corpus",
            "references": "an IEEE reference list built from a draft's own cited citekeys",
            "evidence": (
                "the evidence sidecar rendered beside a draft: each "
                "cited source and the spans its dossier marked quotable"
            ),
            "render": "render a Pandoc-markdown or LaTeX draft to tex/pdf/docx",
            "style": (
                "check a draft's prose against docs/WRITING-STANDARDS.md "
                "-- a review aid, never a gate"
            ),
            "spec": "the outline a book is generated from, and the human sign-off on it",
            "unit": "one unit's generation contract, and the record of its acceptance",
            "registry": (
                "terminology, claims and cross-references over a book's "
                "accepted units -- a review aid, never a gate"
            ),
            "book": (
                "assemble a signed outline and its accepted units into a book, "
                "and read what was built"
            ),
            "tldr": (
                "a one-paragraph summary per citekey, cached beside a "
                "fingerprint of its parsed text"
            ),
            "style-notes": (
                "what one example paper's prose does, per citekey, cached "
                "beside a fingerprint of its parsed text"
            ),
            "figures": "one paper's figures to look at while drafting -- never to reproduce",
            "paper": "one paper's parsed passages, each with the index and digest a pick names",
            "diff": "what changed in a draft since a snapshot: report, redline",
            "tokens": "what a harness session's tokens were spent on, per draft",
            "carry": "copy or move a section or blocks to another draft, evidence and figures too",
            "query": "ask the corpus: ranked papers and their best passages",
            "actions": "the named actions run on selected text: list, save, delete",
            "preferences": "style choices you keep making: list, accept, decline, remove",
        },
    ),
    "review": (
        "thirteen read-only aids over a finished draft; never a gate",
        {
            "provenance": "what in the source supports this claim?",
            "verbatim": "verbatim overlap with one source, or with the whole corpus",
            "coverage": "retrieval surfaced it -- did the draft cite it?",
            "synthesis": "how many sources does each unit of the draft rest on?",
            "figure": "what a TikZ figure's own geometry says about it",
            "uncited": "which sentences of the draft carry no citation?",
            "quotation": "is each quoted span really in the source it cites?",
            "agenda": "one ranked, deduplicated worklist across every other aid",
            "support": "does the cited source entail this claim?",
            "union": "does the assembly still carry every unit's citekeys?",
            "digest": "how much of a verbatim digest is not the sources' own words?",
            "authorship": "who wrote the words, equations, code and figures?",
            "reader": "can the reader on a card follow this draft?",
            "activity": "what changed in each draft, and which reviews are now stale?",
            "results": "what every check of this draft last found, from the filed reports",
            "sources": "the passage and score beside each citation, from the filed reports",
            "candidates": "each section's uncited candidates, from the filed coverage report",
            "uncited-cards": "each uncited sentence, with a source search and an accept command",
            "verbatim-cards": "each copied or restated passage, with its accept command",
            "feedback": "an agent's comments on one section, checked, printed and kept nowhere",
        },
    ),
    "profile": (
        "who a draft is written for, and the way it is written",
        {
            "card": "reader cards: list, show, check, copy, delete",
            "author": "author profiles: list, show, check, copy, delete, print a card",
            "technique": "the techniques a profile chooses from: list, show",
        },
    ),
    "enrich": (
        "Docling -> embeddings/Chroma -> BERTopic -> topic graph: seven stages, whole corpus",
        {},
    ),
    "config": (
        "read and change config.toml -- list, get, set, wizard",
        {
            "list": "every setting, its value and its default",
            "get": "one setting's value and what it does",
            "set": "change settings; all are saved, or none",
            "wizard": "answer the common settings one by one",
        },
    ),
    "init": (
        "scaffold a project directory -- config.toml, .claude/, "
        "papers/, content/ and the prose docs",
        {},
    ),
    "doctor": (
        "probe and report: OS binaries, the enrich extra, torch vs. the GPU "
        "driver, a competing distribution, hook launchers, OpenCode skills, pdf fonts",
        {},
    ),
    "install": (
        "run the install_full_pipeline.sh stages a pip install "
        "cannot do itself -- os-deps, gpu-torch",
        {},
    ),
    "figure": (
        "start, check and look at one figure, and keep the house block current"
        " -- sync, check, new, look",
        {
            "list": "a draft's figures, each with its house style's state and its picture",
            "sync": "stamp, refresh and report the block in figure files",
            "new": "start a figure from a layout's scaffold",
            "look": "see one figure as it will print",
            "check": "report every rule one figure file breaks",
        },
    ),
    "webapp": (
        "serve the webapp on 127.0.0.1 only, behind a printed token, with Claude Code, "
        "Codex or OpenCode as its agent",
        {},
    ),
}


def verbs(name: str) -> dict[str, str]:
    return HELP[name][1]
