import json
import subprocess
from pathlib import Path

import pytest

from chitragupta.core import config, events
from chitragupta.core.corpus import ledger
from chitragupta.core.draft.style.language import rule_filter
from tests._ledger_items import parsed_file
from tests.conftest import add_citable, content_draft, make_reference, REPO_ROOT


@pytest.fixture
def twin_patterns(ledger_con):
    parsed = parsed_file("a2024")
    parsed.write_text(
        "padding " * 50 + "digital twin architecture patterns catalog", encoding="utf-8"
    )
    add_citable(ledger_con, "a2024", title="Twin Patterns")
    ledger.mark_parsed(ledger_con, "a2024", parsed)
    return ledger_con


@pytest.fixture
def drafts_survey(isolated_config):
    path = config.DRAFTS_DIR / "survey.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# s\n", encoding="utf-8")
    return path


@pytest.fixture
def survey_draft(isolated_config):
    path = content_draft(isolated_config, "drafts/topic/survey.md")
    path.write_text("Prose that is simply wrong.\n", encoding="utf-8")
    return path


def with_dossier(draft: Path, text: str) -> Path:
    from chitragupta.core.draft import dossier

    draft.write_text(text, encoding="utf-8", newline="\n")
    dossier.init(draft, "survey")
    return draft


@pytest.fixture
def paper_draft(isolated_config):
    draft = config.DRAFTS_DIR / "tool-paper" / "main.tex"
    draft.parent.mkdir(parents=True)
    draft.write_text("x\n", encoding="utf-8")
    return draft


@pytest.fixture
def figured_paper(ledger_con):
    ledger.upsert_reference(ledger_con, make_reference(citekey="a2024", title="A Paper"))
    config.DOCLING_DIR.mkdir(parents=True, exist_ok=True)
    return ledger_con


def draft_with(body: str, tmp_path: Path) -> Path:
    path = tmp_path / "survey.md"
    path.write_text(body, encoding="utf-8")
    return path


def retrieval_cost(target):
    from chitragupta.core.draft.dossier import _retrieval

    segments = _retrieval.retrieval_cost_by_revision(target)
    return sum(s.calls for s in segments), sum(s.chars for s in segments)


@pytest.fixture
def dossier_draft(isolated_config):
    path = config.DRAFTS_DIR / "dt-for-engineers" / "survey.md"
    path.parent.mkdir(parents=True)
    path.write_text("# A survey\n\n## 1. First\n\ntext\n\n## 2. Second\n\nmore\n", encoding="utf-8")
    return path


@pytest.fixture
def outline_draft(isolated_config):
    path = config.DRAFTS_DIR / "dt-for-engineers" / "survey.md"
    path.parent.mkdir(parents=True)
    path.write_text("# A survey\n\n## 1. First\n\ntext\n", encoding="utf-8")
    return path


VERSIONED_DRAFT = "# A survey\n\n## 1. First\n\ntext\n\n<!-- figure: figures/estimator-loop -->\n"


def versioned_draft(name="survey.md", text=VERSIONED_DRAFT):
    path = config.DRAFTS_DIR / "dt" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


SAMPLE_SURVEY = REPO_ROOT / "docs" / "examples" / "sample-project" / "content" / "drafts"


@pytest.fixture
def drafted(isolated_config):
    from chitragupta.core.draft import dossier
    from tests.webapp._papers import FACTORY, OVERVIEW, SYNC, write

    write((OVERVIEW, SYNC, FACTORY))
    draft = versioned_draft(text=(SAMPLE_SURVEY / "dt-overview" / "survey.md").read_text("utf-8"))
    dossier.init(draft, "survey")
    return draft


def seed_ledger_citekeys(citekeys):
    con = ledger.connect()
    try:
        con.executemany(
            "INSERT INTO items (citekey, status, last_synced) VALUES (?, 'parsed', '2026-01-01')",
            [(key,) for key in citekeys],
        )
        con.commit()
    finally:
        con.close()


def seed_corpus(entries):
    config.PARSED_DIR.mkdir(parents=True, exist_ok=True)
    con = ledger.connect()
    try:
        for entry in entries:
            citekey, title, body = entry[:3]
            collections = entry[3] if len(entry) > 3 else ()
            parsed = config.PARSED_DIR / f"{citekey}.txt"
            parsed.write_text(body, encoding="utf-8")
            con.execute(
                "INSERT INTO items (citekey, title, parsed_path, status, last_synced, "
                "collections) VALUES (?, ?, ?, 'parsed', '2026-01-01', ?)",
                (
                    citekey,
                    title,
                    str(parsed),
                    json.dumps(list(collections)) if collections else None,
                ),
            )
        con.commit()
    finally:
        con.close()


def write_glossary(draft, body):
    from chitragupta.core.draft import dossier

    scope = dossier.dossier_dir(draft) / "scope.md"
    text = scope.read_text(encoding="utf-8")
    head, heading, _ = text.partition("## Glossary\n")
    assert heading, "the shipped scope.md ends with ## Glossary"
    scope.write_text(f"{head}## Glossary\n\n{body}\n", encoding="utf-8")


@pytest.fixture
def grounded(dossier_draft):
    from chitragupta.core.draft import dossier

    draft = dossier_draft
    dossier.init(draft, "survey")
    target = dossier.dossier_dir(draft)
    (target / "evidence.md").write_text(
        "# Kept evidence\n\n## `kept_paper_2024`\n\nWhy it was kept.\n", encoding="utf-8"
    )
    (target / "rejected.md").write_text(
        "# Rejected candidates\n\n| citekey | query that surfaced it | why rejected |\n"
        "|---|---|---|\n| `turned_down_2023` | digital twin | off topic |\n",
        encoding="utf-8",
    )
    (target / "sections.md").write_text(
        "# Sections and their citekeys\n\n| section | citekeys |\n|---|---|\n"
        "| 1. First | `kept_paper_2024` |\n",
        encoding="utf-8",
    )
    dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 2400)
    return target


@pytest.fixture
def doubled_evidence(dossier_draft):
    from chitragupta.core.draft import dossier

    dossier.init(dossier_draft, "survey")
    target = dossier.dossier_dir(dossier_draft)
    (target / "evidence.md").write_text(
        "# Kept evidence\n\n"
        "## `kept_paper_2024`\n\nThe first reading.\n\n"
        "## `kept_paper_2024`\n\nThe second reading.\n",
        encoding="utf-8",
    )
    return target


def fill_dossier(draft, evidence="", sections_rows=""):
    from chitragupta.core.draft import dossier
    from chitragupta.core.draft.dossier import _create

    dossier.init(draft, "deep-research")
    target = dossier.dossier_dir(draft)
    if evidence:
        (target / "evidence.md").write_text(_create._EVIDENCE_TEMPLATE + evidence, encoding="utf-8")
    if sections_rows:
        (target / "sections.md").write_text(
            dossier._SECTIONS_TEMPLATE + sections_rows, encoding="utf-8"
        )
    return target


@pytest.fixture
def renames_draft(isolated_config):
    from chitragupta.core.draft import dossier

    path = config.DRAFTS_DIR / "dt" / "survey.md"
    path.parent.mkdir(parents=True)
    path.write_text(
        "# A survey\n\n## 1. First\n\nAs [@old_2023] shows, not [@old_2023b].\n",
        encoding="utf-8",
    )
    dossier.init(path, "survey")
    target = dossier.dossier_dir(path)
    (target / "evidence.md").write_text(
        "# Kept evidence\n\n## `old_2023`\n\nWhy.\n", encoding="utf-8"
    )
    (target / "sections.md").write_text(
        "# Sections and their citekeys\n\n| section | citekeys |\n|---|---|\n"
        "| 1. First | `old_2023` |\n",
        encoding="utf-8",
    )
    (target / "rejected.md").write_text(
        "# Rejected candidates\n\n| citekey | query that surfaced it | why rejected |\n"
        "|---|---|---|\n| `dropped_2020` | digital twin | off topic |\n",
        encoding="utf-8",
    )
    return path


PRUNE_EVIDENCE = (
    "# Evidence\n\n"
    "## `kept_2024`\n\n"
    "- relevance: still cited\n\n"
    "## `cut_2023`\n\n"
    "- relevance: the sentence citing this was deleted\n"
)


def prune_fixture(draft):
    from chitragupta.core.draft import dossier

    dossier.init(draft, "survey")
    target = dossier.dossier_dir(draft)
    (target / "evidence.md").write_text(PRUNE_EVIDENCE, encoding="utf-8")
    draft.write_text("# A survey\n\n## 1. First\n\nStanding [@kept_2024].\n", encoding="utf-8")
    return target


TWO_BLOCKS = (
    "## `ferko_architecting_2022`\n\n"
    "- relevance: names the service layer this section is about\n"
    '- support: "a digital twin is composed of services"\n\n'
    "## `talasila_composable_2025`\n\n"
    "- relevance: the composition rule the section leans on\n"
    '- support: "twins compose from tool-agnostic parts"\n'
)


ATTRIBUTED_DRAFT = (
    "Opening prose citing [@early_2020].\n"
    "\n"
    "# Title\n"
    "\n"
    "## 1. Background\n"
    "\n"
    "Claims [@a_one_2024] and [@b_two_2024; @a_one_2024].\n"
    "\n"
    "```python\n"
    "# Step 1: not a heading\n"
    'print("[@fenced_9999]")\n'
    "```\n"
    "\n"
    "## 2. Results\n"
    "\n"
    "More [@c_three_2022].\n"
)


OVERLAP_QUOTE = (
    "digital twins for software engineers require continuous "
    "synchronization between the physical system and its virtual "
    "counterpart to remain valid"
)


OVERLAP_REWORDED = (
    "continuous synchronization between the physical system and its "
    "virtual counterpart is required for digital twins for software "
    "engineers to remain valid"
)


OVERLAP_RESTATED = (
    "the paper argues that a digital twin only stays useful if it is "
    "kept in sync with the real system it mirrors"
)


REWORDED_BLOCK = (
    "## `talasila_realising_2024`\n\n"
    "- relevance: names the synchronization requirement\n"
    f"- claim: {OVERLAP_REWORDED}\n"
    f"- quote: {OVERLAP_QUOTE}\n"
)


RESTATED_BLOCK = (
    "## `ferko_architecting_2022`\n\n"
    "- relevance: names the synchronization requirement\n"
    f"- claim: {OVERLAP_RESTATED}\n"
    f"- quote: {OVERLAP_QUOTE}\n"
)


@pytest.fixture
def plain_draft(isolated_config):
    path = content_draft(isolated_config, "drafts/plain.md")
    path.write_text("# Title\n\nNo citations here.\n", encoding="utf-8")
    return path


DIFF_OLD = (
    "# Twins\n\n"
    "## Background\n\nDigital twins mirror physical assets [@sample_dt_overview_2024].\n\n"
    "## Synchronisation\n\nClocks drift between the twin and the asset.\n"
)


DIFF_NEW = DIFF_OLD.replace(
    "Clocks drift between the twin and the asset.",
    "Clocks drift between the twin and its asset, and must be resynchronised "
    "[@sample_dt_sync_2023].",
)


def diff_draft(text=DIFF_OLD, name="survey.md"):
    path = content_draft(config, f"drafts/dt/{name}")
    path.write_text(text, encoding="utf-8")
    return path


def diff_review_dir():
    return config.REVIEW_DIR / "dt"


def seed_diff_keys(con):
    for key in ("sample_dt_overview_2024", "sample_dt_sync_2023"):
        add_citable(con, key)
    con.commit()


def snapshotted_draft(con, *, label=""):
    from chitragupta.core.draft.dossier import _versions

    seed_diff_keys(con)
    path = diff_draft()
    if label:
        _versions.take(path, trigger="manual", label=label)
    else:
        _versions.take(path, trigger="mark-revision", revision_label="tighten sync")
    path.write_text(DIFF_NEW, encoding="utf-8")
    return path


def fake_tex_render(calls):
    def render(request):
        calls.append(request)
        out = Path(request.output_dir)
        out.mkdir(parents=True, exist_ok=True)
        tex = out / "survey.tex"
        tex.write_text("\\documentclass{article}\n", encoding="utf-8")
        return tex

    return render


@pytest.fixture
def redlined(monkeypatch):
    from chitragupta.core.draft import render_output
    from chitragupta.core.draft.draft_diff import _redline

    monkeypatch.setattr(render_output, "render", fake_tex_render([]))

    def redline(old, new, report, out_dir, stem):
        events.note("[pandoc] a note")
        return out_dir / f"{stem}.diff.pdf"

    monkeypatch.setattr(_redline, "redline", redline)
    return diff_review_dir() / "survey.diff.pdf"


def vale_json(paths: list) -> dict:
    result = subprocess.run(
        [
            "vale",
            f"--config={config.VALE_CONFIG_PATH}",
            "--output=JSON",
            "--no-exit",
            f"--filter={rule_filter(None)}",
            *map(str, paths),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout or "{}")


@pytest.fixture
def said():
    found = []
    with events.sink(lambda event: found.append(event["text"])):
        yield found


def drafted_as(body: str, name: str = "survey.md") -> Path:
    path = config.DRAFTS_DIR / "dt" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


def pdf_text(pdf) -> str:
    return subprocess.run(
        ["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=True
    ).stdout


def seed_renames(parsed, renames, stale=()):
    config.PARSED_DIR.mkdir(parents=True, exist_ok=True)
    con = ledger.connect()
    try:
        for key in parsed:
            text = config.PARSED_DIR / f"{key}.txt"
            text.write_text("digital twin text", encoding="utf-8")
            con.execute(
                "INSERT INTO items (citekey, title, status, parsed_path, last_synced) "
                "VALUES (?, ?, 'parsed', ?, 'x')",
                (key, key, str(text)),
            )
        con.executemany(
            "INSERT INTO renames VALUES (?, ?, 'pdf_hash', ?, '2026-11-22')",
            [(old, new, int(same)) for old, new, same in renames],
        )
        con.executemany("INSERT INTO stale_citekeys VALUES (?)", [(key,) for key in stale])
        con.commit()
    finally:
        con.close()


def dossier_payload(argv):
    from chitragupta.cli.draft import _dossier_run, dossier

    args = dossier.build_parser().parse_args(argv)
    return args.command, _dossier_run.COMMANDS[args.command].call(args)


def drift_payload(*reports, ledger="", dossiers_dir=""):
    return {
        "view": "drift",
        "requested": None,
        "ledger": ledger,
        "dossiers_dir": dossiers_dir,
        "dossiers": [report.as_dict() for report in reports],
    }
