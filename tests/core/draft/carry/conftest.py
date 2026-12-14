import shutil
from dataclasses import dataclass
from pathlib import Path

import pytest

from chitragupta.core import config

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
    survey.write_text(text.replace(anchor, FIGURE + "\n" + IMAGE + "\n" + anchor), "utf-8")
    figures = survey.parent / "figures"
    figures.mkdir(exist_ok=True)
    (figures / "sync-loop.tex").write_text("\\begin{tikzpicture}\\end{tikzpicture}\n", "utf-8")
    (figures / "sync-loop.txt").write_text("[asset] <-> [twin]\n", "utf-8")
    (figures / "cell.png").write_bytes(b"\x89PNG cell")


@pytest.fixture
def sample(project):
    drafts = config.DRAFTS_DIR / "dt-overview"
    found = Sample(
        drafts / "survey.md", drafts / "staleness-chapter.md", drafts / "staleness-tutorial.md"
    )
    _add_figure(found.survey)
    with (found.dossier(found.chapter) / "rejected.md").open("a", encoding="utf-8") as handle:
        handle.write(REJECTED_ROW)
    return found


@pytest.fixture
def elsewhere(sample):
    draft = config.DRAFTS_DIR / "other-topic" / "notes.md"
    draft.parent.mkdir()
    shutil.copyfile(sample.chapter, draft)
    shutil.copytree(sample.dossier(sample.chapter), sample.dossier(draft))
    return draft
