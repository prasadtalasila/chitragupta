import json  # rerun: python -m tests.fixtures.citations.make_web_data
import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TARGET = ROOT / "frontend/tests/citations-data.json"
PAPERS = ("W1000000001", "W1000000006", "sample_dt_overview_2024", "sample_ml_anomaly_2023")

OVERVIEW = PAPERS[2]


def answers():
    from chitragupta.core.corpus.citations import build_citations as build
    from tests.citations_project import plant_ledger, plant_network

    plant_ledger()
    found = {"absent": build()}
    plant_network()
    return found | {
        "whole": build(),
        "reviews": build(filters=["work_type:review"]),
        "none": build(filters=["work_type:poster"]),
        "yearDesc": build(sort="year", desc=True),
        "around": {
            "one": build(around=[OVERVIEW], limit=30),
            "two": build(around=[OVERVIEW, PAPERS[0]], limit=30),
            "reviews": build(around=[OVERVIEW], filters=["work_type:review"], limit=30),
            "none": build(around=[OVERVIEW], filters=["work_type:poster"], limit=30),
            "alone": build(around=["sample_ml_anomaly_2023"], limit=30),
            "gone": build(around=["gone", OVERVIEW], limit=30),
        },
        "paper": {name: build(paper=name) for name in PAPERS},
    }


def main():
    with tempfile.TemporaryDirectory() as folder:
        project = Path(folder) / "project"
        shutil.copytree(ROOT / "docs/examples/sample-project", project)
        # Read when chitragupta's config is first imported, so set before answers().
        os.environ["CHITRAGUPTA_PROJECT"] = str(project)
        text = json.dumps(answers(), indent=1, ensure_ascii=False)
    TARGET.write_text(f"{text}\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
