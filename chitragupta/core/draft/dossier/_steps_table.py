"""Each genre's steps, in six stages, as the genre's skill numbers them.

tests/core/draft/test_dossier_steps_skills.py reads every genre's
`SKILL.md` and fails when a step is named by no task, a task names a step
the skill lacks, or a task's command is not in the skill: a skill edit
that adds a step fails until this table follows it.
"""

from typing import Literal, NamedTuple

Rule = Literal[
    "scope",
    "reader",
    "language",
    "retrieved",
    "scored",
    "outline",
    "covered",
    "unrecorded",
    "drafted",
    "sections",
    "gate",
    "agenda",
    "references",
    "rendered",
    "stamped",
]

STAGES = (
    ("scope", "Scope"),
    ("evidence", "Evidence"),
    ("outline", "Outline"),
    ("draft", "Draft"),
    ("check", "Check"),
    ("output", "Output"),
)

# The one task no writer skill numbers: agenda-reviser's.
AGENDA_SKILL = "agenda-reviser"


class TaskSpec(NamedTuple):
    stage: str
    id: str
    label: str
    commands: tuple[str, ...]
    steps: tuple[str, ...]
    rule: Rule


def _t(stage: str, id_: str, label: str, commands: str, steps: str, rule: Rule) -> TaskSpec:
    return TaskSpec(
        stage, id_, label, tuple(filter(None, commands.split(","))), tuple(steps.split()), rule
    )


_OPEN = "draft dossier init"
_SEARCH = "draft retrieve search"
_SCORE = "draft retrieve evidence,draft dossier check-evidence"
_QUERIES = "draft dossier outline,draft retrieve search"
_MAP = "draft dossier sections"
_PROSE = "draft style,review verbatim scan"
_RENDER = "draft render,draft evidence"
_READER = "Name the reader and the scope"
_HEADINGS = "Write a heading for each outline section"


def _agenda() -> TaskSpec:
    return _t("check", "agenda", "Review agenda", "review agenda", "", "agenda")


def _tail(stamp: str) -> TaskSpec:
    return _t("output", "stamp", "Stamp", "draft dossier stamp", stamp, "stamped")


SURVEY = (
    _t("scope", "open", "Open the dossier", _OPEN, "0", "scope"),
    _t("scope", "reader", _READER, _OPEN, "0", "reader"),
    _t("scope", "language", "Record the language", _OPEN, "0", "language"),
    _t("evidence", "retrieve", "Retrieve per sub-theme", _SEARCH, "1 2a 3", "retrieved"),
    _t("evidence", "score", "Score candidates", _SCORE, "2", "scored"),
    _t("outline", "queries", "Run the declared queries", _QUERIES, "1", "outline"),
    _t("outline", "covered", _HEADINGS, "", "6 7 9", "covered"),
    _t("outline", "cluster", "Cluster, and note disagreements", "", "4 5", "unrecorded"),
    _t("draft", "write", "Write the sections", "", "6 7 9", "drafted"),
    _t("draft", "map", "Map sections to citekeys", _MAP, "8", "sections"),
    _t("check", "critique", "Critique against the evidence", "", "10", "unrecorded"),
    _t("check", "gate", "Gate", "draft gate", "11", "gate"),
    _t("check", "prose", "Prose check, verbatim scan", _PROSE, "15 16", "unrecorded"),
    _agenda(),
    _t("output", "references", "References", "draft references", "12", "references"),
    _t("output", "render", "Render, evidence sidecar", _RENDER, "13", "rendered"),
    _t("output", "steering", "Record steering", "", "14", "unrecorded"),
    _tail("17"),
)

THESIS = (
    _t("scope", "open", "Open the dossier", _OPEN, "0", "scope"),
    _t("scope", "reader", _READER, _OPEN, "0", "reader"),
    _t("scope", "language", "Record the language", _OPEN, "0", "language"),
    _t("scope", "question", "Clarify the research question", "", "1", "unrecorded"),
    _t("evidence", "retrieve", "Retrieve per concept", _SEARCH, "2 3", "retrieved"),
    _t("evidence", "score", "Score candidates", _SCORE, "2", "scored"),
    _t("outline", "queries", "Run the declared queries", _QUERIES, "2", "outline"),
    _t("outline", "covered", _HEADINGS, "", "5 6 9", "covered"),
    _t("outline", "disagreements", "Check for disagreement", "", "4", "unrecorded"),
    _t("draft", "write", "Write the chapter", "", "5 6 9", "drafted"),
    _t("draft", "provenance", "Log provenance", "", "7", "unrecorded"),
    _t("draft", "map", "Map sections to citekeys", _MAP, "8", "sections"),
    _t("check", "critique", "Critique against the evidence", "", "10", "unrecorded"),
    _t("check", "gate", "Gate", "draft gate", "11", "gate"),
    _t("check", "prose", "Prose check, verbatim scan", _PROSE, "14 15", "unrecorded"),
    _agenda(),
    _t("output", "render", "Render previews, evidence sidecar", _RENDER, "12", "rendered"),
    _t("output", "steering", "Read as the examiner, record steering", "", "13", "unrecorded"),
    _tail("16"),
)

TEXTBOOK = (
    _t("scope", "open", "Open the dossier", _OPEN, "0", "scope"),
    _t("scope", "reader", _READER, _OPEN, "0", "reader"),
    _t("scope", "language", "Record the language", _OPEN, "0", "language"),
    _t("scope", "objectives", "Objectives and background", "", "1 2", "unrecorded"),
    _t("evidence", "retrieve", "Retrieve for the motivation", _SEARCH, "3", "retrieved"),
    _t("evidence", "score", "Keep diverse evidence per section", "", "4", "scored"),
    _t("outline", "queries", "Run the declared queries", _QUERIES, "3", "outline"),
    _t("outline", "covered", _HEADINGS, "", "5 6 7 8 9", "covered"),
    _t("draft", "write", "Write examples, checks, exercises, summary", "", "5 6 7 8 9", "drafted"),
    _t("draft", "map", "Map the chapter's sections", _MAP, "11", "sections"),
    _t("check", "reread", "Read it as the student", "", "10", "unrecorded"),
    _t("check", "critique", "Critique against the evidence", "", "12", "unrecorded"),
    _t("check", "gate", "Gate", "draft gate", "13", "gate"),
    _t("check", "prose", "Prose check, verbatim scan", _PROSE, "17 18", "unrecorded"),
    _agenda(),
    _t("output", "references", "References", "draft references", "14", "references"),
    _t("output", "render", "Render, evidence sidecar", _RENDER, "15", "rendered"),
    _t("output", "steering", "Record steering", "", "16", "unrecorded"),
    _tail("19"),
)

TUTORIAL = (
    _t("scope", "open", "Name the destination, open the dossier", _OPEN, "1", "scope"),
    _t("scope", "reader", _READER, _OPEN, "1", "reader"),
    _t("scope", "language", "Record the language", _OPEN, "1", "language"),
    _t("evidence", "retrieve", "Retrieve for where to go next", _SEARCH, "6", "retrieved"),
    _t("evidence", "score", "Score candidates", "draft dossier check-evidence", "6", "scored"),
    _t("outline", "queries", "Run the declared queries", _QUERIES, "6", "outline"),
    _t("outline", "covered", _HEADINGS, "", "3 4 5 9", "covered"),
    _t("outline", "analysis", "Do a task analysis", "", "2", "unrecorded"),
    _t("outline", "budget", "Budget the length", "", "7", "unrecorded"),
    _t("draft", "write", "Write the front matter, steps and ending", "", "3 4 5 9", "drafted"),
    _t("draft", "run", "Run it", "", "8", "unrecorded"),
    _t("draft", "reread", "Reread as the beginner", "", "10", "unrecorded"),
    _t("draft", "map", "Map the lesson's outline", _MAP, "11", "sections"),
    _t("check", "critique", "Critique against the evidence", "", "12", "unrecorded"),
    _t("check", "gate", "Gate", "draft gate", "13", "gate"),
    _t("check", "prose", "Prose check, verbatim scan", _PROSE, "17 18", "unrecorded"),
    _agenda(),
    _t("output", "references", "References", "draft references", "14", "references"),
    _t("output", "render", "Render, evidence sidecar", _RENDER, "15", "rendered"),
    _t("output", "steering", "Record steering", "", "16", "unrecorded"),
    _tail("19"),
)

DIGEST = (
    _t("scope", "open", "Open the dossier", _OPEN, "0", "scope"),
    _t("scope", "reader", _READER, _OPEN, "0", "reader"),
    _t("scope", "language", "Record the language", _OPEN, "0", "language"),
    _t("evidence", "retrieve", "Retrieve per theme", _SEARCH, "1 3", "retrieved"),
    _t("evidence", "score", "Score candidates, record passages", "", "2", "scored"),
    _t("outline", "queries", "Run the declared queries", _QUERIES, "1", "outline"),
    _t("outline", "covered", _HEADINGS, "", "6 7 9", "covered"),
    _t(
        "outline",
        "cluster",
        "Cluster, and find disagreements",
        "draft figures",
        "4 5",
        "unrecorded",
    ),
    _t("draft", "write", "Copy the survey exactly", "", "6 7 9", "drafted"),
    _t("draft", "map", "Map sections to citekeys", _MAP, "8", "sections"),
    _t("check", "reread", "Read it as a newcomer", "", "10", "unrecorded"),
    _t("check", "gate", "Gate", "draft gate", "11", "gate"),
    _t("check", "prose", "Prose check", "draft style", "15", "unrecorded"),
    _t(
        "check",
        "reports",
        "Digest and synthesis reports",
        "review digest,review synthesis",
        "16",
        "unrecorded",
    ),
    _t("check", "work", "Work the report", "", "17", "unrecorded"),
    _agenda(),
    _t("output", "references", "References", "draft references", "12", "references"),
    _t("output", "render", "Render", "draft render", "13", "rendered"),
    _t("output", "steering", "Record steering", "", "14", "unrecorded"),
    _tail("18"),
)

DEEP_RESEARCH = (
    _t("scope", "open", "Discover perspectives, open the dossier", _OPEN, "1", "scope"),
    _t("scope", "reader", _READER, _OPEN, "1", "reader"),
    _t("scope", "language", "Record the language", _OPEN, "1", "language"),
    _t("evidence", "retrieve", "Interview each perspective", "", "2", "retrieved"),
    _t(
        "evidence",
        "score",
        "Check the kept evidence",
        "draft dossier check-evidence",
        "2",
        "scored",
    ),
    _t("outline", "queries", "Run the declared queries", "draft dossier outline", "1", "outline"),
    _t("outline", "covered", _HEADINGS, "", "5", "covered"),
    _t("outline", "contradictions", "Map the contradictions", "", "3", "unrecorded"),
    _t("outline", "outline", "Write the outline", "", "4", "unrecorded"),
    _t("draft", "write", "Write the cited sections", "draft dossier brief", "5", "drafted"),
    _t("draft", "map", "Map sections to citekeys", _MAP, "7", "sections"),
    _t("check", "briefing", "Polish, synthesis briefing", "review synthesis", "6", "unrecorded"),
    _t("check", "critique", "Peer review", "", "7", "unrecorded"),
    _t("check", "gate", "Gate", "draft gate", "7", "gate"),
    _t("check", "prose", "Prose check, verbatim scan", _PROSE, "7", "unrecorded"),
    _agenda(),
    _t("output", "references", "References", "draft references", "7", "references"),
    _t("output", "render", "Render, evidence sidecar", _RENDER, "7", "rendered"),
    _t("output", "steering", "Record steering", "", "7", "unrecorded"),
    _tail("7"),
)

TABLES: dict[str, tuple[TaskSpec, ...]] = {
    "survey": SURVEY,
    "thesis-chapter": THESIS,
    "textbook-chapter": TEXTBOOK,
    "tutorial": TUTORIAL,
    "deep-research": DEEP_RESEARCH,
    "digest": DIGEST,
}

SKILLS = {
    "survey": "survey-writer",
    "thesis-chapter": "thesis-chapter-writer",
    "textbook-chapter": "textbook-chapter-writer",
    "tutorial": "tutorial-writer",
    "deep-research": "deep-research",
    "digest": "review-digest",
}
