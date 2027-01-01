import json
import re
import shlex
import shutil
import string
import subprocess

import pytest

from chitragupta.core import config
from chitragupta.core.agent_layout import terminal_layout
from chitragupta.core.policy.actions import Command
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.rows import ROWS
from chitragupta.core.policy.scope import READ, TERMINAL
from chitragupta.core.profile import HEADINGS, parse
from chitragupta.core.profile.cards import DRAFT_READER
from chitragupta.core.review._reader_checks import KINDS, Place, checked, glossary_line
from chitragupta.core.review.feedback import MAX_TEXT
from chitragupta.core.review.reader import build_reader
from chitragupta.core.review.reader._handover import MAX_WORDING, asked_of
from tests.conftest import REPO_ROOT
from tests.core.review.reader_kit import draft, made_draft, read_as, wording
from tests.kits.book import write_book_spec
from tests.skill_text import collapsed
from tests.test_skill_harness_copies import ROOTS, SUFFIX, folder

WRITER, READER = "reader-card-writer", "reader-read-through"
READING = REPO_ROOT / ".claude/skills/reader-read-through/references/reading.md"
CARDS = REPO_ROOT / "assets/profiles/readers/cards"
COMMAND = re.compile(r"python -m chitragupta\.([a-z]+(?: [a-z][a-z-]*)*)")
FENCE = re.compile(r"^ *```(\w+)\n(.*?)^ *```", re.M | re.S)
BIB_KEY = re.compile(r"@\w+\{([^,\s]+),")
HARNESSES = sorted(ROOTS)
BOOK = """# Twins

- solutions: none

## Part I: One {#part-one}

### Data {#ch-data}

### Models {#ch-models}
"""

harnesses = pytest.mark.parametrize("harness", HARNESSES)


def text(harness, name):
    return (folder(harness, name) / "SKILL.md").read_text(encoding="utf-8")


def sources():
    found = {f"{h}/{n}": text(h, n) for h in HARNESSES for n in (WRITER, READER)}
    return {**found, "reading.md": READING.read_text(encoding="utf-8")}


def fences(said, kind):
    return [body for found, body in FENCE.findall(said) if found == kind]


def is_command(words):
    verbs = {row.verb for row in ROWS}
    parts = words.split()
    return any(" ".join(parts[:length]) in verbs for length in (2, 3))


@pytest.mark.parametrize("source", sorted(sources()))
def test_each_file_names_only_commands_that_exist(source):
    named = COMMAND.findall(collapsed(sources()[source]))
    assert named
    assert [words for words in named if not is_command(words)] == []


@pytest.mark.parametrize("source", sorted(sources()))
def test_no_file_holds_a_citekey(source):
    said = sources()[source]
    bibs = REPO_ROOT.glob("docs/examples/*/papers/*.bib")
    keys = {key for bib in bibs for key in BIB_KEY.findall(bib.read_text(encoding="utf-8"))}
    assert keys
    assert [key for key in keys if key in said] == []
    assert "[@" not in said and "\\cite" not in said


@harnesses
def test_a_fresh_subagent_reads_and_is_given_a_fixed_message(harness):
    said = text(harness, READER)
    flat = collapsed(said)
    assert "fresh subagent" in flat
    assert "nothing else" in flat
    (message,) = fences(said, "text")
    assert message.splitlines()[0].startswith(f"Read `{READING.relative_to(REPO_ROOT).as_posix()}`")
    labels = [line.split(":")[0] for line in message.splitlines() if re.match(r"[A-Z]\w+: ", line)]
    assert labels == ["Draft", "Scope", "Card", "Part"]


@harnesses
def test_it_stops_where_no_subagent_can_start(harness):
    flat = collapsed(text(harness, READER))
    after = flat.split("If you cannot start one", 1)[1]
    assert "new conversation" in after[:300]
    assert "stop" in after[:400]


def test_an_old_report_is_told_from_a_new_reading(draft):
    read_as(draft, [wording()])
    (note,) = build_reader(draft, card="mine", formats=("md",))["notes"]
    line = note.split(". ")[0]
    assert line in collapsed(READING.read_text(encoding="utf-8"))
    for harness in HARNESSES:
        assert line.split(":")[0] in collapsed(text(harness, READER))


@harnesses
def test_a_doubt_whether_a_reading_was_filed_is_settled_by_the_command(harness):
    said = collapsed(text(harness, READER))
    assert "If in doubt, run `python -m chitragupta.review reader <draft>` alone" in said


@harnesses
def test_neither_skill_edits_a_draft_and_a_fix_goes_to_the_reviser(harness):
    reviser = f"`draft-reviser{SUFFIX[harness]}`"
    assert f"to {reviser}, word for word" in collapsed(text(harness, READER))
    for name in (WRITER, READER):
        assert "Never edits the draft" in text(harness, name)


def test_the_reader_is_told_to_ask_for_no_agent_and_to_brief_first():
    said = collapsed(READING.read_text(encoding="utf-8"))
    assert "start no other agent" in said
    assert "--brief" in said and "alone" not in said.lower()
    assert f"at most {MAX_WORDING} items" in said
    assert f"at most {MAX_TEXT} characters each" in said


def test_the_reader_is_told_what_a_known_word_is_and_when_it_means_something_else():
    said = collapsed(READING.read_text(encoding="utf-8"))
    assert '`"sense": "other"`' in said and "the known words | known |" in said
    assert "in the same sense:** known. Drop the finding" in said


@harnesses
def test_with_no_card_named_the_drafts_own_reader_reads_it(harness):
    said = collapsed(text(harness, READER))
    assert f"Otherwise `{DRAFT_READER}`, whom `scope.md` describes under `## Reader`" in said
    assert f"`Card: {DRAFT_READER}`" in collapsed(READING.read_text(encoding="utf-8"))


@harnesses
@pytest.mark.parametrize("name", ["draft-reviser", "corpus-reviser"])
def test_a_reviser_keeps_the_words_its_reader_knows(harness, name):
    said = collapsed(text(harness, name))
    assert re.search(r"(Keep the|Leave each) `###` parts? (of|under its) `## Reader`", said)


def search_line():
    said = READING.read_text(encoding="utf-8")
    (search,) = [body.strip() for body in fences(said, "bash") if body.startswith("grep")]
    return search


def searching(words, chapter):
    options = search_line().split(" -e ")[0]
    path = chapter.relative_to(config.CONTENT_DIR.parent).as_posix()
    return " ".join([options, *(f'-e "{word}"' for word in words), path])


def allowed(line):
    root = config.CONTENT_DIR.parent
    found = [decide(Command(line), each, terminal_layout(root)) for each in (READ, TERMINAL)]
    return all(each.verdict == "allow" for each in found)


def marks():
    said = collapsed(READING.read_text(encoding="utf-8"))
    listed = said.split("what stands before one of these: ")[1].split(", a `/` between spaces")[0]
    return {two or one for two, one in re.findall(r"`` (.) ``|`(.)`", listed)}


def search_programs():
    said = collapsed(READING.read_text(encoding="utf-8"))
    return re.search(r"or the word `(\w+)` or `(\w+)`, which are search programs", said).groups()


def before_a_mark(term):
    stops = "".join(re.escape(mark) for mark in sorted(marks()))
    words = "|".join(search_programs())
    return re.split(rf"[{stops}]| / |[^\x00-\x7f]|\b(?:{words})\b", term)[0].strip()


def test_one_allowed_search_covers_every_term_and_every_chapter(draft):
    said, search = READING.read_text(encoding="utf-8"), search_line()
    assert search.count(" -e ") == search.count("<chapter>") == 2
    chapter = draft.relative_to(config.CONTENT_DIR.parent).as_posix()
    assert allowed(search.replace("<chapter>", chapter))
    assert said.index(search) < said.index("Write `reader.json`")


@pytest.mark.skipif(shutil.which("grep") is None, reason="grep is not installed")
def test_the_search_finds_each_term_as_it_is_written(draft):
    draft.write_text(
        "Bayes' theorem\nC++ code\nThe Moment of Inertia\nan eagle\n", encoding="utf-8"
    )
    line = searching(["Bayes", "C++", "moment of inertia", "e.g."], draft)
    assert allowed(line)
    root = config.CONTENT_DIR.parent
    found = subprocess.run(shlex.split(line), cwd=root, capture_output=True, text=True, check=True)
    assert [hit.split(":")[0] for hit in found.stdout.splitlines()] == ["1", "2", "3"]


def test_what_a_search_stops_at_is_what_the_policy_refuses(draft):
    # Beside a bracketed term, where the policy is strictest about a wildcard.
    def refused(*placed):
        return {
            mark
            for mark in string.punctuation
            if not all(allowed(searching(["f(x)", each.format(mark)], draft)) for each in placed)
        }

    assert refused("x{0}", "{0}x", "x{0}y", "{0}x]") == marks()
    assert refused("x {0} y") == marks() | {"/"}
    assert not allowed(searching(["Itô"], draft))
    assert [word for word in search_programs() if allowed(searching([f"a {word}"], draft))] == []
    assert allowed(
        searching(["f(x)", "C++", "x+y", "e.g.", "CI/CD", before_a_mark("fault tree")], draft)
    )


def test_every_term_of_the_samples_can_be_searched_for(draft):
    cards = [parse(path.read_text(encoding="utf-8"))[0] for path in sorted(CARDS.glob("*.md"))]
    terms = {
        name
        for card in cards
        for name in (
            *(term.term for term in (*card.free, *card.remind, *card.explain)),
            *(meaning.split(":")[0] for meaning in card.meanings),
        )
    }
    words = sorted(before_a_mark(term) for term in terms)
    assert "Bayes" in words
    assert [word for word in words if len(word) < 2] == []
    assert allowed(searching(words, draft))


def test_the_json_example_passes_the_checks(ledger_con, isolated_config):
    (example,) = fences(READING.read_text(encoding="utf-8"), "json")
    raw = json.loads(example)
    assert raw["card"] == "ece-me"
    asked = asked_of(raw)
    quotes = "\n\n".join(found["quote"] for found in asked.findings)
    draft = made_draft(f"# T\n\n{quotes}\n", "twins/ch-models.md")
    at = Place(draft, draft.read_text(encoding="utf-8"), "ece-me", set())
    found = [checked(said, at) for said in asked.findings]
    assert {each["kind"] for each in found} == set(KINDS)
    assert all(each["rule"] for each in found if each["kind"] == "wording")
    book = write_book_spec(draft.parent, BOOK)
    (line,) = asked.glossary
    earlier = made_draft(f"# Data\n\n{line['sentence']}\n\n## Glossary\n", "twins/ch-data.md")
    taught = {"terms": [], "no_glossary": [], "drafts": [str(earlier)], "book": str(book)}
    assert glossary_line(line, {**taught, "notes": []}, set())["title"] == "Data"


@harnesses
def test_the_writer_names_every_heading_of_a_card(harness):
    said = text(harness, WRITER)
    assert [name for name in HEADINGS if f"## {name}`" not in said] == []


def test_the_sample_the_writer_shows_holds_the_headings_it_names():
    card, problems = parse((CARDS / "ece-me.md").read_text(encoding="utf-8"))
    assert problems == [] and card.free and card.remind and card.explain
