import functools
import json
import re
from pathlib import Path
from typing import NamedTuple

import pytest

from tests.document_schemas import schema_path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCANNED = (
    ".claude/skills",
    ".claude/skills-common",
    ".claude/hooks",
    ".claude/agents",
    ".agents",
    ".opencode",
)
SCANNED_SUFFIXES = {".md", ".py", ".js", ".sh"}
INSTALLED_DEPENDENCIES = "node_modules"
JSON_FLAG = "--json"
BASELINE_FLAG = "--baseline"
RECHECK = "recheck"
REPORT = "report"
SEGMENT = re.compile(r"(?P<name>[A-Za-z_]\w*|\*)(?P<index>\[\d*\])?")
COMMAND = re.compile(r"\bchitragupta[. ](?P<noun>[a-z]+)(?P<words>(?: [a-z][a-z-]*(?= |$))*)")
PUNCTUATION = re.compile(r"[\"',\[\]()]")
INLINE_CODE = "`"
CONTINUATION = re.compile(r"\\\n\s*")


class Row(NamedTuple):
    reader: str
    verb: str
    path: str
    view: str | None = None


AGENDA_REVISERS = (
    ".claude/skills/agenda-reviser/SKILL.md",
    ".agents/skills/agenda-reviser/SKILL.md",
    ".opencode/skills/agenda-reviser-opencode/SKILL.md",
)
AGENDA_REPORT_PATHS = (
    "pass_bound",
    "objective_class_count",
    "items[].id",
    "items[].class",
    "items[].unattended",
    "items[].summary",
    "items[].detail.message",
    "items[].detail.verbatim_id",
    "items[].detail.severity",
    "stale_spans[].section",
)
AGENDA_RECHECK_PATHS = (
    "not_refreshed",
    "refresh_errors.*",
    "resolved[].id",
    "persisting",
    "new[].unattended",
    "objective_delta",
    "objective_new",
    "objective_after",
)
DIGESTS = (
    ".claude/skills/review-digest/SKILL.md",
    ".agents/skills/review-digest/SKILL.md",
    ".opencode/skills/review-digest-opencode/SKILL.md",
)
DOSSIER_EXPLORERS = (
    ".claude/skills/dossier-explorer/SKILL.md",
    ".agents/skills/dossier-explorer/SKILL.md",
    ".opencode/skills/dossier-explorer-opencode/SKILL.md",
)
SECTION_FEEDBACKS = (
    ".claude/skills/section-feedback/SKILL.md",
    ".agents/skills/section-feedback/SKILL.md",
    ".opencode/skills/section-feedback-opencode/SKILL.md",
)
FEEDBACK_PATHS = (
    "comments",
    "comments[].line",
    "comments[].kind",
    "comments[].quote",
    "comments[].text",
    "comments[].warnings",
    "dropped",
)
DISCOVER_PATHS = (
    "view",
    "rows",
    "rows[].path",
    "rows[].in_ledger",
    "rows[].across_drafts",
    "gaps",
    "truncated",
)
DIGEST_COPYING = ".claude/skills-common/references/digest-copying.md"
REPAIR_PROSE = ".claude/skills/agenda-reviser/references/repair-prose.md"
REPAIR_MISSING = ".claude/skills/agenda-reviser/references/repair-missing-citekey.md"
REPAIR_VERBATIM = ".claude/skills/agenda-reviser/references/repair-verbatim-run.md"
RE_GROUNDING = ".claude/skills/draft-reviser/references/re-grounding.md"
DIGEST_REPAIR = ".claude/skills/review-digest/references/digest.md"
CRITIQUE = ".claude/skills-common/references/critique.md"
VERBATIM_SCAN = ".claude/skills-common/references/verbatim-scan.md"
STYLE_HOOK = ".claude/hooks/style_check_hook.py"
DOSSIER_PATHS = (
    "dossiers[0].corpus_available",
    "dossiers[0].files[].present",
    "dossiers[0].recorded",
    "dossiers[0].current",
    "dossiers[0].renamed.*.new",
    "dossiers[0].renamed.*.same_pdf",
    "dossiers[0].renamed.*.sections",
    "dossiers[0].unresolved_collections",
    "dossiers[0].missing.*",
    "dossiers[0].candidates[].citekey",
    "dossiers[0].candidates[].title",
    "dossiers[0].candidates[].queries",
    "dossiers[0].reconsider[].citekey",
    "dossiers[0].reconsider[].title",
    "dossiers[0].reconsider[].reason",
)
STYLE_PATHS = (
    "drafts",
    "drafts[].language",
    "drafts[].findings[].count",
    "drafts[].findings[].line",
    "drafts[].findings[].rule",
    "drafts[].findings[].message",
)
VERBATIM_FINDING_PATHS = (
    "findings[].id",
    "findings[].draft_text",
    "findings[].citekey",
    "findings[].page",
    "findings[].end_page",
    "min_run",
)

ROWS = (
    *(Row(r, "review agenda", p, REPORT) for r in AGENDA_REVISERS for p in AGENDA_REPORT_PATHS),
    *(Row(r, "review agenda", p, RECHECK) for r in AGENDA_REVISERS for p in AGENDA_RECHECK_PATHS),
    Row(REPAIR_PROSE, "review agenda", "items[].summary", REPORT),
    Row(REPAIR_PROSE, "review agenda", "items[].detail.message", REPORT),
    Row(REPAIR_PROSE, "review agenda", "items[].unattended", REPORT),
    Row(REPAIR_PROSE, "review agenda", "objective_delta", RECHECK),
    Row(REPAIR_MISSING, "review agenda", "items[].citekey", REPORT),
    Row(REPAIR_MISSING, "review agenda", "items[].section", REPORT),
    Row(REPAIR_VERBATIM, "review agenda", "items[].detail.verbatim_id", REPORT),
    *(Row(REPAIR_VERBATIM, "review verbatim scan", p) for p in VERBATIM_FINDING_PATHS),
    *(Row(RE_GROUNDING, "draft dossier status", p) for p in DOSSIER_PATHS),
    *(Row(r, "draft dossier discover", p) for r in DOSSIER_EXPLORERS for p in DISCOVER_PATHS),
    *(Row(r, "review feedback", p) for r in SECTION_FEEDBACKS for p in FEEDBACK_PATHS),
    *(Row(r, "draft paper", p) for r in DIGESTS for p in ("source", "passages[].label")),
    *(Row(r, "draft paper", "passages[].text") for r in DIGESTS),
    Row(DIGEST_COPYING, "draft paper", "passages[].label"),
    Row(DIGEST_REPAIR, "review digest", "resolved[].id", RECHECK),
    Row(DIGEST_REPAIR, "review digest", "new", RECHECK),
    Row(DIGEST_REPAIR, "review digest", "fell", RECHECK),
    Row(CRITIQUE, "review verbatim scan", "tiers_not_run"),
    Row(CRITIQUE, "review verbatim recheck", "objective_delta"),
    Row(CRITIQUE, "draft style", "drafts[].findings"),
    Row(VERBATIM_SCAN, "review verbatim scan", "tiers_not_run[].reason"),
    Row(VERBATIM_SCAN, "review verbatim scan", "findings[].severity"),
    Row(VERBATIM_SCAN, "review verbatim scan", "findings[].quoted"),
    Row(VERBATIM_SCAN, "review verbatim scan", "findings[].cites_source"),
    *(Row(STYLE_HOOK, "draft style", p) for p in STYLE_PATHS),
    Row(
        ".claude/skills/demo-recorder/scripts/tour.sh",
        "draft style",
        "drafts[0].findings[0].occurrences[0].id",
    ),
)
NAMES_NO_FIELD = {".claude/skills/figure-drawer/references/check.md": "figure check"}
RUNS_A_SCRIPT_NOT_A_DOCUMENT = {".claude/hooks/code_standards_hook.py": "code_standards.py"}


@functools.cache
def schema(verb: str) -> dict:
    return json.loads(schema_path(verb).read_text(encoding="utf-8"))


def members(node: dict, defs: dict) -> list[dict]:
    if "$ref" in node:
        return members(defs[node["$ref"].rsplit("/", 1)[1]], defs)
    if "anyOf" in node:
        return [found for member in node["anyOf"] for found in members(member, defs)]
    return [node]


def child(node: dict, name: str) -> dict | None:
    if name == "*":
        values = node.get("additionalProperties")
        return values if isinstance(values, dict) else None
    return node.get("properties", {}).get(name)


def step(nodes: list[dict], segment: str, defs: dict) -> list[dict]:
    match = SEGMENT.fullmatch(segment)
    if match is None:
        return []
    found = [c for node in nodes if (c := child(node, match["name"])) is not None]
    found = [member for c in found for member in members(c, defs)]
    if match["index"]:
        found = [m for c in found if "items" in c for m in members(c["items"], defs)]
    return found


def resolve(document: dict, path: str, view: str | None = None) -> list[dict]:
    defs = document.get("$defs", {})
    nodes = members(document, defs)
    if view is not None:
        nodes = [n for n in nodes if n.get("properties", {}).get("view", {}).get("const") == view]
    for segment in path.split("."):
        nodes = step(nodes, segment, defs)
    return nodes


def invoked(text: str) -> set[tuple[str, bool]]:
    found = set()
    lines = CONTINUATION.sub(" ", text).splitlines()
    for span in (span for line in lines for span in line.split(INLINE_CODE)):
        if JSON_FLAG not in span:
            continue
        flat = " ".join(PUNCTUATION.sub(" ", span).split())
        for match in COMMAND.finditer(flat):
            found.add((f"{match['noun']}{match['words']}", BASELINE_FLAG in flat))
    return found


def json_readers(root: Path) -> dict[str, set[tuple[str, bool]]]:
    readers = {}
    for top in SCANNED:
        base = root.joinpath(*top.split("/"))
        files = sorted(base.rglob("*")) if base.is_dir() else []
        for path in files:
            installed = INSTALLED_DEPENDENCIES in path.relative_to(base).parts
            if installed or path.suffix not in SCANNED_SUFFIXES or not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            if JSON_FLAG in text:
                readers[path.relative_to(root).as_posix()] = invoked(text)
    return readers


def is_union(verb: str) -> bool:
    return schema_path(verb).is_file() and "anyOf" in schema(verb)


def unlisted(readers: dict[str, set[tuple[str, bool]]], rows=ROWS) -> list[str]:
    listed = {(row.reader, row.verb) for row in rows} | set(NAMES_NO_FIELD.items())
    rechecks = {(row.reader, row.verb) for row in rows if row.view == RECHECK}
    known = {reader for reader, _ in listed} | set(RUNS_A_SCRIPT_NOT_A_DOCUMENT)
    problems = [
        f"{reader}: reads --json and has no row" for reader in readers if reader not in known
    ]
    for reader, calls in sorted(readers.items()):
        for verb, baseline in sorted(calls):
            if reader in RUNS_A_SCRIPT_NOT_A_DOCUMENT or (reader, verb) not in listed:
                problems.append(f"{reader}: {verb} --json has no row")
            elif baseline and is_union(verb) and (reader, verb) not in rechecks:
                problems.append(f"{reader}: {verb} --baseline --json has no {RECHECK} row")
    return problems


@pytest.mark.parametrize("row", ROWS, ids=lambda row: f"{row.reader}:{row.verb}:{row.path}")
def test_every_row_resolves_in_its_schema(row):
    assert resolve(schema(row.verb), row.path, row.view), row


@pytest.mark.parametrize("verb", sorted({row.verb for row in ROWS}))
def test_a_union_verb_row_names_its_view_and_a_plain_one_does_not(verb):
    views = {row.view for row in ROWS if row.verb == verb}
    if is_union(verb):
        assert None not in views
        assert all(resolve(schema(verb), "view", view) for view in views)
    else:
        assert views == {None}


def test_every_reader_named_exists():
    named = {row.reader for row in ROWS} | set(NAMES_NO_FIELD) | set(RUNS_A_SCRIPT_NOT_A_DOCUMENT)
    assert [r for r in sorted(named) if not REPO_ROOT.joinpath(*r.split("/")).is_file()] == []


def test_every_json_reliance_in_a_skill_or_hook_has_a_row():
    assert unlisted(json_readers(REPO_ROOT)) == []


def test_the_scan_finds_every_reader_it_names():
    readers = json_readers(REPO_ROOT)
    assert set(AGENDA_REVISERS) | {RE_GROUNDING, CRITIQUE, STYLE_HOOK} <= set(readers)
    assert ("review agenda", True) in readers[AGENDA_REVISERS[0]]
    assert ("draft style", False) in readers[STYLE_HOOK]
    assert set(NAMES_NO_FIELD) | set(RUNS_A_SCRIPT_NOT_A_DOCUMENT) <= set(readers)


def test_a_reader_that_names_no_field_names_a_real_verb():
    for reader, verb in NAMES_NO_FIELD.items():
        assert schema_path(verb).is_file()
        assert verb.split()[-1] in REPO_ROOT.joinpath(*reader.split("/")).read_text(
            encoding="utf-8"
        )


def test_the_script_hook_runs_its_script_and_no_chitragupta_document():
    readers = json_readers(REPO_ROOT)
    for reader, script in RUNS_A_SCRIPT_NOT_A_DOCUMENT.items():
        assert script in REPO_ROOT.joinpath(*reader.split("/")).read_text(encoding="utf-8")
        assert readers[reader] == set()


class TestResolver:
    def test_a_nested_union_resolves_through_any_member(self):
        assert resolve(schema("review agenda"), "items[].detail.verbatim_id", REPORT)
        assert resolve(schema("draft dossier status"), "dossiers[].files[].present")

    @pytest.mark.parametrize(
        ("verb", "path", "view"),
        [
            ("review agenda", "items[].nonexistent", REPORT),
            ("review agenda", "items[].detail.nonexistent", REPORT),
            ("review agenda", "objective_delta", REPORT),
            ("review agenda", "pass_bound", RECHECK),
            ("review agenda", "pass_bound[]", REPORT),
            ("review agenda", "items[x].id", REPORT),
            ("review agenda", "items", "nonexistent"),
            ("review digest", "resolved", REPORT),
            ("draft dossier status", "dossiers[0].same_pdf", None),
            ("draft dossier status", "dossiers[0].renamed.same_pdf", None),
            ("draft style", "drafts.*", None),
        ],
    )
    def test_a_path_the_schema_lacks_resolves_to_nothing(self, verb, path, view):
        assert resolve(schema(verb), path, view) == []


def planted(root: Path, reader: str, text: str) -> dict[str, set[tuple[str, bool]]]:
    path = root.joinpath(*reader.split("/"))
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    return json_readers(root)


class TestScan:
    def test_an_unlisted_skill_is_caught(self, tmp_path):
        readers = planted(
            tmp_path, ".claude/skills/new/SKILL.md", "python -m chitragupta.draft gate <d> --json\n"
        )
        assert readers == {".claude/skills/new/SKILL.md": {("draft gate", False)}}
        assert unlisted(readers) == [
            ".claude/skills/new/SKILL.md: reads --json and has no row",
            ".claude/skills/new/SKILL.md: draft gate --json has no row",
        ]

    def test_an_unlisted_verb_in_a_listed_reader_is_caught(self, tmp_path):
        readers = planted(
            tmp_path, REPAIR_MISSING, "python -m chitragupta.review agenda <d> \\\n    --json\n"
        )
        assert unlisted(readers) == []
        readers[REPAIR_MISSING].add(("draft gate", False))
        assert unlisted(readers) == [f"{REPAIR_MISSING}: draft gate --json has no row"]

    def test_a_baseline_run_needs_a_recheck_row(self, tmp_path):
        text = "python -m chitragupta.review agenda <d> \\\n    --baseline <b> --json\n"
        readers = planted(tmp_path, REPAIR_MISSING, text)
        assert readers == {REPAIR_MISSING: {("review agenda", True)}}
        assert unlisted(readers) == [
            f"{REPAIR_MISSING}: review agenda --baseline --json has no recheck row"
        ]

    def test_a_hook_reading_its_own_script_is_caught_once_it_runs_a_document(self, tmp_path):
        hook = ".claude/hooks/code_standards_hook.py"
        readers = planted(
            tmp_path, hook, '[sys.executable, "-m", "chitragupta.draft", "style", "--json"]\n'
        )
        assert readers == {hook: {("draft style", False)}}
        assert unlisted(readers) == [f"{hook}: draft style --json has no row"]

    def test_a_mention_with_no_command_and_other_files_are_not_invocations(self, tmp_path):
        planted(
            tmp_path, ".opencode/skills/x/notes.txt", "python -m chitragupta.draft gate --json\n"
        )
        planted(tmp_path, ".opencode/node_modules/x/index.js", "chitragupta.draft gate --json\n")
        text = "`--json` prints data; run `python -m chitragupta.draft gate` and `agenda --json`.\n"
        readers = planted(tmp_path, ".agents/skills/x/SKILL.md", text)
        assert readers == {".agents/skills/x/SKILL.md": set()}
