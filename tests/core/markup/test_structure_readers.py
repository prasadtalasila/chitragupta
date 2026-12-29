import json

import pytest

from chitragupta.core.draft import citation_gate
from tests.conftest import REPO_ROOT
from tests.kits import structure

FIXTURES = REPO_ROOT / "tests" / "fixtures" / "structure"
VERDICTS = json.loads((FIXTURES / "gate_verdicts.json").read_text(encoding="utf-8"))
SAMPLES = [
    pytest.param(group, name, row["text"], row["read_by"], id=f"{group}: {name}")
    for group, rows in json.loads((FIXTURES / "readers.json").read_text(encoding="utf-8")).items()
    for name, row in rows.items()
]


@pytest.mark.parametrize("draft", VERDICTS)
def test_the_gate_reads_the_recorded_citations_of_each_draft(draft):
    path = REPO_ROOT / draft
    found = citation_gate.extract_citekeys_for(path, path.read_text(encoding="utf-8"))
    assert " ".join(f"{line}:{key}" for line, key in found) == VERDICTS[draft]


@pytest.mark.parametrize("group, name, text, read_by", SAMPLES)
def test_each_reader_reads_the_recorded_samples(
    group, name, text, read_by, isolated_config, tmp_path, monkeypatch
):
    structure.patched(monkeypatch)
    latex = name.startswith("tex")
    draft = structure.Draft(tmp_path / ("draft.tex" if latex else "draft.md"), text)
    assert structure.read_by(structure.readers(group, latex), draft) == read_by
