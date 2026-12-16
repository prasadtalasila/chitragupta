import shutil
from dataclasses import dataclass
from pathlib import Path

import pytest

from chitragupta.core import _journal_steps, config
from chitragupta.core.draft.carry.apply import apply_carry
from chitragupta.core.draft.carry.plan import Request, plan_carry
from chitragupta.core.draft.dossier import draft_relpath

FIGURE = "<!-- figure: figures/sync-loop -->\nThe synchronisation loop of a twin.\n"
IMAGE = "![Cell layout](figures/cell.png)\n"
REJECTED_ROW = (
    "| `sample_std_interop_2021` | staleness budgets | about integration, not staleness |\n"
)


@dataclass
class Sample:
    survey: Path
    chapter: Path
    tutorial: Path

    def dossier(self, draft):
        return config.DOSSIERS_DIR / draft.parent.name / draft.stem


def _add_figure(survey):
    text = survey.read_text(encoding="utf-8")
    anchor = "## 3. Using the state stream"
    survey.write_text(
        text.replace(anchor, FIGURE + "\n" + IMAGE + "\n" + anchor), "utf-8", newline="\n"
    )
    figures = survey.parent / "figures"
    figures.mkdir(exist_ok=True)
    (figures / "sync-loop.tex").write_text(
        "\\begin{tikzpicture}\\end{tikzpicture}\n", "utf-8", newline="\n"
    )
    (figures / "sync-loop.txt").write_text("[asset] <-> [twin]\n", "utf-8", newline="\n")
    (figures / "cell.png").write_bytes(b"\x89PNG cell")


@pytest.fixture
def sample(project):
    drafts = config.DRAFTS_DIR / "dt-overview"
    found = Sample(
        drafts / "survey.md", drafts / "staleness-chapter.md", drafts / "staleness-tutorial.md"
    )
    _add_figure(found.survey)
    with (found.dossier(found.chapter) / "rejected.md").open(
        "a", encoding="utf-8", newline="\n"
    ) as handle:
        handle.write(REJECTED_ROW)
    return found


@pytest.fixture
def elsewhere(sample):
    draft = config.DRAFTS_DIR / "other-topic" / "notes.md"
    draft.parent.mkdir()
    shutil.copyfile(sample.chapter, draft)
    shutil.copytree(sample.dossier(sample.chapter), sample.dossier(draft))
    return draft


CITES_TABLE = "The strategies are compared in <!-- tableref: strategies -->.\n"
TABLE = (
    "| Strategy | Volume |\n"
    "| --- | --- |\n"
    "| event-driven | low |\n"
    "\n"
    ": Strategies, judged by <!-- equationref: staleness -->.\n"
    "<!-- table: strategies -->\n"
)
EQUATION = "<!-- equation: staleness -->\n<!-- math -->\n```\ns = t_r - t_w\n```\n"
USES_SPANS = "Here `t_r` is the read time, `404` is code, and the Read time (RT) matters.\n"
MATH_MD = (
    "# Mathematics\n"
    "\n"
    "| ASCII in the draft | LaTeX |\n"
    "| --- | --- |\n"
    "| `s = t_r - t_w` | `s = t_r - t_w` |\n"
    "| `t_r` | `t_r` |\n"
    "| `t_w` | `t_w` |\n"
    "\n"
    "## Not mathematics\n"
    "\n"
    "| Code in the draft |\n"
    "| --- |\n"
    "| `404` |\n"
    "\n"
    "## Symbols\n"
    "\n"
    "| Symbol | Meaning |\n"
    "| --- | --- |\n"
    "| `t_r` | **Read time (RT)** |\n"
    "| `t_w` | **Staleness**, its write time |\n"
)
READ_TIME = "- **Read time (RT)** -- the moment a reading is used,\n  by whoever reads it.\n"


def _put(text, anchor, block):
    return text.replace(anchor, block + "\n" + anchor)


def extend(sample):
    text = sample.survey.read_text(encoding="utf-8")
    text = _put(text, "Trust is behavioural", CITES_TABLE)
    text = _put(text, "## 4. Integrating", TABLE)
    text = _put(text, "## 6. Conclusion", EQUATION + "\n" + USES_SPANS)
    sample.survey.write_text(text, encoding="utf-8", newline="\n")
    dossier = sample.dossier(sample.survey)
    (dossier / "math.md").write_text(MATH_MD, encoding="utf-8", newline="\n")
    with (dossier / "scope.md").open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(READ_TIME)
    return text


def cited_only_in(survey, heading, key):
    text = survey.read_text(encoding="utf-8")
    start = text.index(heading)
    end = text.index("\n## ", start)
    survey.write_text(
        text[:start].replace(f"[@{key}]", "")
        + text[start:end]
        + text[end:].replace(f"[@{key}]", "").replace(f"@{key}", ""),
        encoding="utf-8",
        newline="\n",
    )


def abandoned(sample, monkeypatch, failing):
    real = _journal_steps._place_one

    def refused(entry, guard, overwritten):
        if entry["path"] == draft_relpath(failing):
            raise OSError("disk full")
        real(entry, guard, overwritten)

    monkeypatch.setattr(_journal_steps, "_place_one", refused)
    applied = apply_carry(
        plan_carry(
            sample.survey, sample.chapter, Request(section="4. Integrating with everything else")
        )
    )
    monkeypatch.setattr(_journal_steps, "_place_one", real)
    return applied["carry"]
