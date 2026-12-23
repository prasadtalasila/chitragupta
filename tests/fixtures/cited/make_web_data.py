import json  # rerun: python -m tests.fixtures.cited.make_web_data
import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TARGET = ROOT / "frontend/tests/cited-data.json"
SAMPLES = ROOT / "docs/examples"
SHAPES = Path(__file__).parent
DRAFTS = sorted(
    [*SAMPLES.glob("*/content/drafts/**/*.md"), *SAMPLES.glob("*/content/drafts/**/*.tex")]
) + [SHAPES / "shapes.md", SHAPES / "shapes.tex"]


def rendered():
    """Reads each draft's sentences from a copy of it in the configured project."""
    from chitragupta.core import config
    from chitragupta.core.review.sources import build_sources

    found = {}
    for path in DRAFTS:
        draft = config.DRAFTS_DIR / "cited" / path.name
        draft.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, draft)
        found[path.relative_to(ROOT).as_posix()] = build_sources(draft)["sentences"]
    return f"{json.dumps(found, indent=1, ensure_ascii=False)}\n"


def main():
    with tempfile.TemporaryDirectory() as folder:
        project = Path(folder) / "project"
        shutil.copytree(ROOT / "docs/examples/sample-project", project)
        # Read when chitragupta's config is first imported, so set before rendered().
        os.environ["CHITRAGUPTA_PROJECT"] = str(project)
        text = rendered()
    TARGET.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
