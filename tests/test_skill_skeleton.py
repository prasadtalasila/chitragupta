import re
from pathlib import Path

import pytest

from chitragupta.core.draft.dossier._points import parse
from chitragupta.core.draft.dossier._points_markers import LABELS
from chitragupta.core.draft.dossier._stage import SKELETON_GENRES, UNWRITTEN
from chitragupta.core.draft.dossier._steps_table import SKILLS as GENRE_SKILLS
from tests.conftest import REPO_ROOT
from tests.skill_text import cited, collapsed
from tests.test_skill_harness_copies import ROOTS, SUFFIX, folder

WRITER, EXPANDER = "skeleton-writer", "skeleton-expander"
ROWS = {
    "Survey": "survey",
    "Textbook chapter": "textbook-chapter",
    "Thesis chapter": "thesis-chapter",
}
COMMAND = re.compile(r"^ *python -m chitragupta\.[^\n]+", re.M)
STEP = re.compile(r"^(\d+)\. \*\*", re.M)
WORDS = ("Brief", "Claim", "Query", "Pick", "Point")
GENRE_STEPS = REPO_ROOT / ".claude" / "skills-common" / "references" / "genre-steps.md"

both = pytest.mark.parametrize("name", [WRITER, EXPANDER])
harnesses = pytest.mark.parametrize("harness", sorted(ROOTS))
genres = pytest.mark.parametrize("label", sorted(ROWS))


def body(harness, name):
    return (folder(harness, name) / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)[2]


def steps(text):
    process = text.split("## Process\n", 1)[1].split("\n## ", 1)[0]
    marks = [*STEP.finditer(process)]
    ends = [mark.start() for mark in marks[1:]] + [len(process)]
    return [process[mark.start() : end] for mark, end in zip(marks, ends)]


def genre_row(harness, label):
    line = next(
        x for x in body(harness, EXPANDER).splitlines() if x.lstrip().startswith(f"| {label}")
    )
    return line.split("|")[2]


def bold_titles(text):
    return {collapsed(title) for title in re.findall(r"\*\*(.+?)\*\*", text, re.S)}


def section(text, heading):
    return text.split(heading, 1)[1].split("\n## ", 1)[0]


def word_rows(text):
    rows = [line.split("|")[1:-1] for line in text.splitlines() if line.startswith("|")]
    return {row[0].strip(): row for row in rows if row[0].strip() in WORDS}


def test_the_expanders_table_has_a_row_for_each_skeleton_genre():
    assert sorted(ROWS.values()) == sorted(SKELETON_GENRES)
    rows = re.findall(r"^ +\| (\w[^|]*?) \|", body("claude", EXPANDER), re.M)
    assert rows == ["Genre", *ROWS]


@harnesses
@genres
def test_every_file_the_expander_sends_a_genre_to_exists(harness, label):
    paths = re.findall(r"`([^`]+\.md)`", genre_row(harness, label))
    genre = ROWS[label]
    assert f"docs/writing-standards/genres/{genre}.md" in paths
    skill = GENRE_SKILLS[genre] + SUFFIX[harness]
    assert any(path.endswith(f"/{skill}/SKILL.md") for path in paths)
    assert [path for path in paths if not (REPO_ROOT / path).is_file()] == []


@harnesses
@genres
def test_every_step_the_expander_names_is_a_step_of_that_genres_skill(harness, label):
    named = re.findall(r"\*\*(.+?)\*\*", genre_row(harness, label))
    skill = "\n".join(steps(body(harness, GENRE_SKILLS[ROWS[label]])))
    titles = {
        collapsed(title) for title in re.findall(r"^\d+[a-z]?\. \*\*(.+?)\*\*", skill, re.M | re.S)
    }
    assert len(named) >= 3
    assert [title for title in named if title not in titles] == []


@harnesses
def test_the_table_check_catches_a_renamed_step(harness):
    named = re.findall(r"\*\*(.+?)\*\*", genre_row(harness, "Survey"))
    renamed = body(harness, "survey-writer").replace("**Draft**", "**Write**")
    assert "Draft" in named and "Draft" not in bold_titles(renamed)


@harnesses
@both
def test_both_skills_move_the_stage(harness, name):
    stage = "skeleton" if name == WRITER else "expanding"
    commands = [line.strip() for line in COMMAND.findall(body(harness, name))]
    assert f"python -m chitragupta.draft dossier stage content/drafts/<path> {stage}" in commands


@harnesses
def test_the_expander_saves_the_skeleton_before_any_other_command(harness):
    text = body(harness, EXPANDER)
    first = COMMAND.search(text).group().strip()
    assert first.endswith("dossier stage content/drafts/<path> expanding")
    assert "before you read or write anything else" in collapsed(steps(text)[0])


@harnesses
def test_the_expander_asks_once_and_settles_with_points(harness):
    first = collapsed(steps(body(harness, EXPANDER))[0])
    assert "Ask **once**, about the whole list" in first
    assert "dossier points content/drafts/<path> --settle <id> same --settle <id> cut" in first
    assert "run the first command again" in first


@harnesses
def test_the_writer_runs_nothing_that_belongs_to_a_finished_draft(harness):
    text = body(harness, WRITER)
    for command in (
        "draft render",
        "draft references",
        "dossier stamp",
        "draft style",
        "draft evidence",
    ):
        assert command not in text


@harnesses
def test_the_writers_last_step_ends_the_run_and_names_what_not_to_do(harness):
    last = collapsed(steps(body(harness, WRITER))[-1])
    assert "the run is finished" in last
    for word in ("prose", "critique", "References", "render", "prose check", "stamp"):
        assert word in last
    assert not COMMAND.search(steps(body(harness, WRITER))[-1])


@harnesses
def test_the_writer_plans_the_skeleton_before_it_retrieves(harness):
    commands = [line.strip() for line in COMMAND.findall(body(harness, WRITER))]
    init = next(i for i, line in enumerate(commands) if "dossier init" in line)
    search = next(i for i, line in enumerate(commands) if "retrieve search" in line)
    assert commands[init].endswith("--genre <genre> --skeleton")
    assert init < search


@harnesses
def test_the_writer_checks_the_outline_before_it_marks_the_skeleton_ready(harness):
    found = steps(body(harness, WRITER))
    check = next(i for i, step in enumerate(found) if "against the outline" in step)
    ready = next(i for i, step in enumerate(found) if "dossier stage" in step)
    assert check < ready
    assert "**Not grounded:**" in found[check] and "**Unused pick:**" in found[check]


@harnesses
@both
def test_every_step_ends_on_done_when(harness, name):
    lacking = [step[:60] for step in steps(body(harness, name)) if "Done when" not in step]
    assert lacking == []


@harnesses
def test_the_writer_names_every_marker_the_core_reads_and_no_other(harness):
    text = body(harness, WRITER)
    assert set(re.findall(r"\*\*([A-Z][\w ]+):\*\*", text)) == set(LABELS)


def test_the_writers_example_reads_as_a_point_and_a_figure_idea():
    example = body("claude", WRITER).split("```markdown\n", 1)[1].split("```", 1)[0]
    found = parse(Path("survey.md"), example)
    assert [entry.kind for entry in found.entries] == ["point", "figure"]
    assert found.entries[0].citekeys == ("key",)
    assert len(found.entries[0].text.split()) <= 20
    assert found.unparsed == ()


@harnesses
def test_the_expander_never_fills_in_the_authors_result(harness):
    text = collapsed(body(harness, EXPANDER))
    assert "`**Your result:**` stays exactly as it is." in text
    assert "never fill it in" in text


@harnesses
def test_the_writer_names_the_skill_for_each_genre_it_refuses(harness):
    text = section(body(harness, WRITER), "## When to invoke")
    others = {skill for genre, skill in GENRE_SKILLS.items() if genre not in SKELETON_GENRES}
    assert [skill for skill in others if f"`{skill}{SUFFIX[harness]}`" not in text] == []


def test_the_genre_steps_and_the_writer_define_the_same_five_words():
    shared = word_rows(section(GENRE_STEPS.read_text(encoding="utf-8"), "## 4. "))
    writer = word_rows(section(body("claude", WRITER), "## The five words"))
    assert set(shared) == set(writer) == set(WORDS)
    for word in WORDS[:4]:
        assert shared[word][1:3] == writer[word][1:3]


def test_the_genre_steps_say_what_a_brief_and_the_other_claim_are():
    text = collapsed(section(GENRE_STEPS.read_text(encoding="utf-8"), "## 4. "))
    assert "**Obey a `brief:`; never print or quote it.**" in text
    assert "`evidence.md` block is not the outline's `claim:`" in text
    assert "claims have no ids" in text


@harnesses
def test_the_writer_reads_the_genre_steps_behind_a_condition(harness):
    path = ".claude/skills-common/references/genre-steps.md"
    numbers = {number for name, number in cited(body(harness, WRITER)) if name == path}
    assert numbers == {"1", "2", "3", "4", "5", "6", "8"}


@harnesses
def test_draft_reviser_routes_every_unwritten_stage_and_the_renamed_heading(harness):
    text = body(harness, "draft-reviser")
    row = next(x for x in text.splitlines() if "`- stage: skeleton`" in x)
    suffix = SUFFIX[harness]
    assert f"`{EXPANDER}{suffix}`" in row and f"`{WRITER}{suffix}`" in row
    assert [stage for stage in UNWRITTEN if stage not in row] == []
    assert 'dossier rename-heading <draft> --from "<old>" --to "<new>" --apply' in text


@harnesses
@pytest.mark.parametrize("genre", SKELETON_GENRES)
def test_each_genre_skill_sends_a_skeleton_to_the_writer(harness, genre):
    when = section(body(harness, GENRE_SKILLS[genre]), "## When to invoke")
    assert f"A skeleton of points is `{WRITER}{SUFFIX[harness]}`'s." in when


@both
def test_the_description_carries_the_words_an_author_asks_with(name):
    text = (folder("claude", name) / "SKILL.md").read_text(encoding="utf-8").split("---\n")[1]
    asked = "write a survey skeleton" if name == WRITER else "expand the skeleton"
    assert f'"{asked}"' in text


@harnesses
def test_the_expander_asks_the_author_before_it_renames_a_heading(harness):
    found = steps(body(harness, EXPANDER))
    renames = collapsed(next(step for step in found if "dossier rename-heading" in step))
    assert renames.index("ask the author") < renames.index("dossier rename-heading")
    assert "does not replace your question" in renames
