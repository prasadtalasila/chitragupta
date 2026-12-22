"""`dossier outline`, `brief`, `skeleton` and `declare-author`'s parsers: the leaves that
read or write `outline.md` and the kept evidence a section draws on."""

DRAFT_PATH_HELP = "Path to the draft under content/drafts/"
JSON_HELP = "Print the result as JSON instead of as text"


def add_outline_parser(sub) -> None:
    p_outline = sub.add_parser(
        "outline",
        help="Read and validate outline.md -- the human's per-section brief/claim/queries/picks",
    )
    p_outline.add_argument("draft", help="Draft path, or the dossier directory itself")
    p_outline.add_argument(
        "--check", action="store_true", help="Report shape problems without printing the sections"
    )
    p_outline.add_argument("--json", action="store_true", help=JSON_HELP)


def add_brief_parser(sub) -> None:
    p_brief = sub.add_parser(
        "brief", help="The kept evidence for one section, for a subagent to read"
    )
    p_brief.add_argument("draft", help="Draft path, or the dossier directory itself")
    p_brief.add_argument("citekeys", nargs="*", help="Citekeys to print the blocks for")
    p_brief.add_argument("--section", help="Take the citekeys from this sections.md row instead")
    p_brief.add_argument(
        "--check", action="store_true", help="Report what resolves without printing the blocks"
    )
    p_brief.add_argument("--json", action="store_true", help=JSON_HELP)


def add_skeleton_parser(sub) -> None:
    p_skeleton = sub.add_parser(
        "skeleton",
        help="Write outline.md from the draft's title and headings; never over an existing one",
    )
    p_skeleton.add_argument("draft", help=DRAFT_PATH_HELP)
    p_skeleton.add_argument("--json", action="store_true", help=JSON_HELP)


def add_declare_author_parser(sub) -> None:
    p_declare = sub.add_parser(
        "declare-author",
        help="Say who wrote the text of a draft that nothing recorded",
    )
    p_declare.add_argument("draft", help=DRAFT_PATH_HELP)
    p_declare.add_argument(
        "--author", required=True, help="`agents`, or the id of the person who wrote it"
    )
    p_declare.add_argument(
        "--at", help="Only up to this snapshot: its number, label or folder name"
    )
    p_declare.add_argument(
        "--unrecorded",
        action="store_true",
        help="Only the change the journal does not hold yet",
    )
    p_declare.add_argument("--json", action="store_true", help=JSON_HELP)
