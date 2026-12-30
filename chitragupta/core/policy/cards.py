"""What `decide`'s reasons say: the card a person reads on *ask*, and the message the model gets on
*deny*.
"""

from dataclasses import dataclass
from typing import Literal

from chitragupta.core.policy import lines, reach, rows

Reason = Literal[
    "listed",
    "read_root",
    "known_tool",
    "scope_file",
    "network",
    "always_denied",
    "protected",
    "not_plain",
    "other_program",
    "unlisted",
    "outside_scope",
    "first_write",
    "other_draft",
    "write_flag",
    "every_time",
    "sign_off",
    "read_outside",
    "unknown_tool",
    "environment",
    "unplaced_search",
    "search_action",
    "too_long",
    "expansion",
    "above_private",
    "moved",
    "secret_file",
    "rewriting",
    "cancelled",
    "reading",
]

Answer = Literal["once", "draft", "conversation", "deny"]

ALLOWED = frozenset({"listed", "read_root", "known_tool"})

WHY: dict[str, str] = {
    "not_plain": "It is not one plain command: it holds an operator, a substitution, "
    "a redirect, an expansion, a newline or an environment assignment.",
    "other_program": "It runs a program other than `python -m chitragupta.<layer>`.",
    "unlisted": "This command is on neither list the agent may run without asking.",
    "outside_scope": "It writes outside what this conversation may change.",
    "first_write": "First write to `{bind}`. *For this draft* lets the agent write it, its "
    "dossier and its figures without asking, until you choose Take back in the draft's "
    "toolbar or start a new conversation.",
    "other_draft": "Outside the bound draft, `{draft}`. *For this draft* moves the "
    "conversation to `{bind}`, and `{draft}` becomes read only.",
    "write_flag": "An option on this command selects a write this conversation may not make.",
    "every_time": "Only a person decides this: it asks every time, and no answer covers "
    "the next one.",
    "sign_off": "It records a sign-off in your name.",
    "read_outside": "It reads a file outside the project, or searches a directory other than "
    "`content/` and the skill directories, which can reach past them.",
    "unknown_tool": "It uses a tool the approval policy does not know.",
    "reading": "It saves a reader report, and the webapp follows no such reading: nothing beside "
    "the draft would say that it runs.",
    "environment": "It can print the environment, which holds secrets such as the OpenCode "
    "server's password. It asks every time.",
}

MESSAGES: dict[str, str] = {
    "rewriting": "Answer with the replacement words alone. Tools are off for this request.",
    "cancelled": "Refused: the person cancelled this reading. Stop now, and hand nothing over.",
    "scope_file": "Refused: the webapp's own files, its scope variable, `CODEX_HOME`, "
    "the person's Codex home, the person's OpenCode data and config, and the OpenCode "
    "server's password are not the agent's to read, name or change.",
    "network": "Refused: the agent has no network access.",
    "always_denied": "Refused: the agent never runs this command. The person runs it "
    "themselves, in a terminal or from the webapp.",
    "unplaced_search": "Refused: the line names a search program (`rg`, `grep -r`, `find`, "
    "`fd`, `ag`, `ack`, `tree`, `du`, `git grep`, `ls -R`) where the approval policy cannot "
    "place it: after a program it does not know, inside a quoted string, or as a word "
    "another program reads, as in `which rg`. A search it cannot place is refused wherever "
    "it would start. Name no search program in the line, or run `grep` without `-r` on "
    "named files.",
    "search_action": "Refused: this search has an option that runs a program or writes a "
    "file (such as `find -exec`, `-delete` or `-fprint`, `fd -x`, `rg --pre`), and it names "
    "a path outside the project. Search with read-only options only.",
    "too_long": f"Refused: the line is longer than {reach.MAX_LINE // 1024} KiB, or holds a "
    f"word longer than {reach.MAX_WORD // 1024} KiB, which is more than the approval "
    "policy reads. Split it into shorter commands, and write long text to a file with "
    "the file tool.",
    "protected": "Refused: the agent never writes the bibliography, `papers/`, the ledger, "
    "the agent configuration directories, the root's `AGENTS.md` and `CLAUDE.md`, or its "
    "`opencode.json` and `opencode.jsonc`.",
    "expansion": "Refused: the shell would expand `{word}`, so the approval policy cannot "
    "tell what it reaches. Write the value out, and run each command on its own: no "
    "loop, no `cd` and no `$?` in the same line.",
    "moved": "Refused: the line changes directory (`cd`, `pushd` or a subshell) and then "
    "searches or names a relative path, so the approval policy cannot tell where it "
    "reaches. Drop the `cd` and run each command from the project root, naming paths "
    "such as `content/drafts`.",
    "secret_file": "Refused: the agent may not read `{word}`. The root's `config.toml`, any "
    "`.env` file, anything under a `.git` entry and a file with a second hard link can hold "
    "keys, so none is read by any name or link. Ask the person for what you need from it.",
    "above_private": "Refused: `{word}` holds folders the agent may not reach, so the "
    "approval policy refuses any line naming it. Name a path below it, such as `content`.",
}

SHOWN_WORD = 80


_PREFERENCES = (
    "It changes what the style check reports and what the skills are told, in every draft of "
    "this project."
)

ROW_NOTES: dict[int, str] = {
    106: "It is refused if the draft has no outline yet: only a person starts one.",
    139: "It keeps this query and its results on the Query page's Saved tab.",
    142: "It files this text as the saved query's summary, and replaces the one it has.",
    143: "It deletes a saved query with its passages and summary. Nothing keeps a copy.",
    145: "It adds this query and its passages to a section of the draft's outline. It is refused "
    "if the draft has no outline yet: only a person starts one.",
    147: "It changes the actions offered on a selection, for everyone who uses this project.",
    148: "It deletes a saved action, or gives a built-in one its first wording back.",
    **dict.fromkeys((150, 151, 152), _PREFERENCES),
}


def message(reason: str, word: str = "") -> str:
    shown = word.replace("`", "'")
    if len(shown) > SHOWN_WORD:
        shown = shown[: SHOWN_WORD - 1] + "…"
    return MESSAGES[reason].format(word=shown) if "{word}" in MESSAGES[reason] else MESSAGES[reason]


def why(reason: str, bind: str | None = None, draft: str | None = None) -> str:
    """`bind` is the draft *for this draft* would bind, `draft` the one the scope binds now."""
    return WHY[reason].format(bind=bind, draft=draft)


# With no grant, *for this conversation* would have nothing to store.
def answers(grants: tuple[tuple[str, ...], ...], bind: str | None = None) -> tuple[Answer, ...]:
    drafted: tuple[Answer, ...] = ("draft",) if bind else ()
    granted: tuple[Answer, ...] = ("conversation",) if grants else ()
    return ("once", *drafted, *granted, "deny")


def several(why: str, verdicts: list[tuple[str, str]]) -> str:
    listed = (f"- `{subject}`: {'allowed' if v == 'allow' else 'asks'}" for subject, v in verdicts)
    return "\n".join([why, "", *listed])


@dataclass(frozen=True)
class SignOff:
    verb: str
    book: str
    unit: str | None
    by: str | None


_SHAPES = {
    "draft spec sign": (("book",), {"--by": "once", "--json": "flag"}),
    "draft unit accept": (("book", "unit"), {"--source": "many", "--json": "flag"}),
}


def parsed(rest: tuple[str, ...], options: dict[str, str]) -> tuple[list, dict] | None:
    """The positionals and each option's value, a flag's empty; None for a word it cannot place."""
    positionals: list[str] = []
    values: dict[str, str] = {}
    words = iter(rest)
    for word in words:
        if not word.startswith("-"):
            positionals.append(word)
            continue
        head, equals, value = word.partition("=")
        matches = [option for option in options if lines.abbreviates(head, option)]
        if len(matches) != 1:
            return None
        kind = options[matches[0]]
        if kind == "flag":
            if equals:
                return None
            values[matches[0]] = ""
            continue
        given = value if equals else next(words, None)
        if given is None or (kind == "once" and matches[0] in values):
            return None
        values[matches[0]] = given
    return positionals, values


def sign_off_subject(line: str) -> SignOff | None:
    """None when its words cannot be read."""
    words = lines.command(line)
    entry = lines.entry(words) if words else None
    verb = rows.ENTRIES[entry] if entry else None
    if verb not in _SHAPES:
        return None
    names, options = _SHAPES[verb]
    found = parsed(words[len(entry) :], options)
    if found is None or len(found[0]) != len(names):
        return None
    positionals, values = found
    if verb == "draft spec sign":
        return SignOff(verb, positionals[0], None, values.get("--by", ""))
    return SignOff(verb, positionals[0], positionals[1], None)


def sign_off_card(subject: SignOff | None, digest: str) -> str:
    if subject is None:
        return (
            "This records a sign-off in your name, and its words could not be read, "
            "so what it records is unknown. Deny it, and run it yourself if you meant to."
        )
    if subject.verb == "draft spec sign":
        signer = f"signed as `{subject.by}`" if subject.by else "signed with no name"
        return (
            f"This records that YOU approved outline `{subject.book}` at digest "
            f"`{digest}`, {signer}. Approve only if you have read it."
        )
    return (
        f"This records that YOU accepted unit `{subject.unit}` of `{subject.book}` at "
        f"digest `{digest}`. Approve only if you have read it."
    )
