import pytest

from tests.test_skill_harness_copies import ROOTS, SKILLS, folder

GENRE_TARGET = 12_000
OTHER_TARGET = 8_000
SLACK = 1_000
GENRES = {
    "review-digest",
    "skeleton-expander",
    "skeleton-writer",
    "survey-writer",
    "textbook-chapter-writer",
    "thesis-chapter-writer",
    "tutorial-writer",
}
_LATER = "#1091: shrinks to its target in its own PR"

BUDGET = {
    "agenda-reviser": (
        19_500,
        "#1174: +500 for the person-requested quote: exception. "
        "#1091: deduplicated from 28 KB; it runs unattended repairs, so every "
        "guardrail stays inline beside its command, and the rest is commands and "
        "tested text (plans/1091-ledger-agenda-reviser.md)",
    ),
    "ai-images": (6_500, None),
    "book-assembler": (
        10_000,
        "The assembly is code now (`draft book assemble`): the skill runs it, routes "
        "each stop to its owner and presents the sign-off, and the conventions it "
        "followed by hand stay in latex-conventions.md for the findings that cite them",
    ),
    "corpus-reviser": (
        12_000,
        "#1460: +500 for the closing step that records the session's tokens against the draft. "
        "#1091: deduplicated from 12.8 KB; it states only how its pass differs from "
        "draft-reviser's loop, and the rest is its guardrails, routing table, three "
        "closing steps' commands and tested text (plans/1091-ledger-corpus-reviser.md)",
    ),
    "deep-research": (
        21_300,
        "#1489: +300 to list the author's wording preferences where the dossier is read, "
        "and to name them in each writer's brief. "
        "#1460: +500 for the closing step that records the session's tokens against the draft. "
        "#1393: +500 to name the five argument fields in the steps that read "
        "them and to write and reread the arc; the rest is in genre-steps.md. "
        "#1091: deduplicated from 41 KB against genre-steps, its agents' own files "
        "and report.md, the critique loop behind its pointer; seven phases of "
        "dispatch packets, transcription and commands remain, and the target is "
        "a guideline (plans/1091-skill-shrink.md, Decision 1)",
    ),
    "demo-recorder": (6_200, None),
    "docs-updater": (6_000, None),
    "dossier-explorer": (4_000, None),
    "reader-card-writer": (4_000, None),
    "reader-read-through": (4_000, None),
    "section-feedback": (4_000, None),
    "draft-reviser": (
        25_200,
        "#1489: +100 to list the author's wording preferences where the dossier is read. "
        "#1491: +500 to route a skeleton to the skill that expands it, and to offer "
        "rename-heading for a heading that outline.md names differently. "
        "#1460: +500 for the closing step that records the session's tokens against the draft. "
        "#1272: +500 to read outline.md's picks: as evidence the person chose. "
        "#1174: +500 for the person-requested quote: line. "
        "#1091: deduplicated from 29 KB; agenda-reviser and corpus-reviser follow "
        "its loop by step number, so every step stays complete inline, and the "
        "rest is commands and tested text (plans/1091-ledger-draft-reviser.md)",
    ),
    "figure-drawer": (7_500, None),
    "review-digest": (
        18_000,
        "#1448: +500 to name draft paper for reading and finding a source's "
        "passages, in place of the raw sidecar path. "
        "#1393: +500 for the one line saying a digest takes no arc and no "
        "argument framing from survey-writer's steps. "
        "#1091: deduplicated, then the six passages #1173 cut restored; the rest is "
        "commands, the digest format and tested text, and the target is a guideline "
        "(plans/1091-skill-shrink.md, Decision 1)",
    ),
    "skeleton-expander": (
        13_700,
        "#1489: +200 to list the author's wording preferences where the dossier is read. "
        "#1491: it closes three genres' drafts, so the gate, render, scan and stamp "
        "commands and the genre table of step titles to read stay inline, and so do the "
        "rules on the author's cuts, which no shared reference holds",
    ),
    "skeleton-writer": (
        12_500,
        "#1491: a trial run found the search options, an unused pick's block and the genre's "
        "opening rules unclear for a skeleton; each is now said in the step that needs it",
    ),
    "skill-bench": (5_000, None),
    "survey-writer": (
        15_700,
        "#1491: +100 to send a request for a skeleton to skeleton-writer. "
        "#1489: +100 to list the author's wording preferences where the dossier is read. "
        "#1460: +500 for the closing step that records the session's tokens against the draft. "
        "#1393: +1000 to name the five argument fields in the steps that read "
        "them and to write and reread the arc; the rest is in genre-steps.md. "
        "#1091: deduplicated from 32 KB, then the critique loop moved behind its "
        "pointer; the rest is commands and tested text, and the target is a "
        "guideline (plans/1091-skill-shrink.md, Decision 1)",
    ),
    "textbook-chapter-writer": (
        17_400,
        "#1489: +400 to list the author's wording preferences where the dossier is read. "
        "#1132: +500 for the Check yourself step, its rules behind a reference file. "
        "#1139: +500 to name the Solutions and hints subsection a book moves or hides. "
        "#1091: deduplicated from 32 KB, with the critique loop behind its pointer; "
        "the rest is commands, tested text and the steps an optional-citation genre "
        "adds, and the target is a guideline (plans/1091-skill-shrink.md, Decision 1)",
    ),
    "thesis-chapter-writer": (
        17_000,
        "#1181: +1000 for the step line that sends a dossier with style.md to "
        "learnt-style.md; the procedure itself lives there. "
        "#1393: +1000 to name the five argument fields in the steps that read "
        "them and to write and reread the arc; the rest is in genre-steps.md. "
        "#1091: deduplicated from 34 KB with the critique loop behind its pointer; "
        "the rest is commands, the figure stub and tested text, and the target is a "
        "guideline (plans/1091-skill-shrink.md, Decision 1)",
    ),
    "tutorial-writer": (
        18_000,
        "#1181: +1000 for the step line that sends a dossier with style.md to "
        "learnt-style.md; the procedure itself lives there. "
        "#1091: deduplicated from 34 KB, critique loop behind its pointer; the "
        "rest is commands, the run-it step and tested text, and the target is a "
        "guideline (plans/1091-skill-shrink.md, Decision 1)",
    ),
}


def target(name: str) -> int:
    return GENRE_TARGET if name in GENRES else OTHER_TARGET


def largest_copy(name: str) -> int:
    return max(len((folder(h, name) / "SKILL.md").read_bytes()) for h in ROOTS)


def test_every_skill_has_a_budget_and_no_budget_is_orphaned():
    assert sorted(BUDGET) == SKILLS


@pytest.mark.parametrize("name", SKILLS)
@pytest.mark.parametrize("harness", sorted(ROOTS))
def test_each_copy_is_under_its_cap(name, harness):
    cap, _ = BUDGET[name]
    size = len((folder(harness, name) / "SKILL.md").read_bytes())
    assert size <= cap, (
        f"{size} bytes over a cap of {cap}: move prose to references/; commands "
        "stay in SKILL.md. Or raise the cap in this table with a reason"
    )


@pytest.mark.parametrize("name", SKILLS)
def test_no_cap_keeps_more_than_the_slack(name):
    cap, _ = BUDGET[name]
    size = largest_copy(name)
    assert cap - size <= SLACK, f"lower the cap to {-(-size // 1_000) * 1_000}"


@pytest.mark.parametrize("name", SKILLS)
def test_a_cap_above_its_target_says_why(name):
    cap, reason = BUDGET[name]
    if cap > target(name):
        assert reason, f"{name}'s cap of {cap} is above its {target(name)} target"
    else:
        assert reason is None, "a cap at or under its target needs no reason"
