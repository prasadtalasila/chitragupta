import pytest

from chitragupta.core import results
from chitragupta.core.policy import binding, draft_paths, rows
from chitragupta.core.policy.draft_paths import Roots

B4_WRITES = {row.number for row in rows.ROWS if row.draft and row.tier != 1}


def test_the_table_holds_b4s_32_write_rows():
    assert set(binding.ROLES) == B4_WRITES
    assert len(B4_WRITES) == 32


@pytest.mark.parametrize("number", sorted(B4_WRITES))
def test_every_path_argument_of_a_row_has_a_role_and_every_role_an_argument(registry, number):
    invocation = results.INVOCATIONS[rows.BY_NUMBER[number].verb]
    names = {argument.name for argument in invocation.arguments}
    paths = {
        argument.name
        for argument in invocation.arguments
        if getattr(argument, "kind", None) == "path"
    }
    roles = set(binding.ROLES[number])
    assert paths <= roles <= names


@pytest.fixture
def paths(tmp_path):
    content = tmp_path / "content"
    roots = Roots(
        tmp_path, content / "drafts", content / "dossiers", content / "rendered", content / "review"
    )
    return draft_paths.of(roots, "content/drafts/rag/survey.md")


@pytest.fixture
def at(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return lambda relative: tmp_path / relative


@pytest.mark.parametrize(
    "number, arguments",
    [
        (39, {"input_path": "content/drafts/rag/survey.md"}),
        (
            39,
            {"input_path": "./content/drafts/rag/survey.md", "output_dir": "content/rendered/rag"},
        ),
        (39, {"input_path": "content/drafts/rag/survey.md", "csl": "/etc/x.csl"}),
        (14, {"draft": "content/dossiers/rag/survey"}),
        (34, {"log": "content/drafts/rag/../rag/survey.md"}),
        (82, {"draft": "content/drafts/rag/survey.md", "baseline": "/tmp/b.json"}),
        (91, {"paths": ["content/drafts/rag/figures", "content/drafts/rag/figures/a.tex"]}),
        (93, {"figures_dir": "content/drafts/rag/figures"}),
        (94, {"figure": "content/drafts/rag/figures/flow.tex"}),
        (
            95,
            {"figure": "content/drafts/rag/figures/f.tex", "draft": "content/drafts/rag/survey.md"},
        ),
    ],
)
def test_arguments_on_the_drafts_paths_are_bound(paths, at, number, arguments):
    assert binding.unbound(number, arguments, paths) is None


@pytest.mark.parametrize(
    "number, arguments, stray",
    [
        (
            39,
            {"input_path": "content/drafts/rag/other.md"},
            ("input_path", "content/drafts/rag/other.md"),
        ),
        (
            39,
            {"input_path": "content/drafts/rag/survey.md", "output_dir": "out"},
            ("output_dir", "out"),
        ),
        (38, {"draft": None}, ("draft", None)),
        (14, {"draft": "content/dossiers/rag/other"}, ("draft", "content/dossiers/rag/other")),
        (91, {"paths": []}, ("paths", None)),
        (
            91,
            {"paths": ["content/drafts/rag/figures", "content/drafts"]},
            ("paths", "content/drafts"),
        ),
        (
            93,
            {"figures_dir": "content/drafts/x/figures"},
            ("figures_dir", "content/drafts/x/figures"),
        ),
        (94, {"figure": "content/drafts/rag/flow.tex"}, ("figure", "content/drafts/rag/flow.tex")),
        (95, {"figure": "content/drafts/rag/figures/f.tex", "draft": "b.md"}, ("draft", "b.md")),
    ],
)
def test_the_first_argument_off_the_drafts_paths_is_named(paths, at, number, arguments, stray):
    assert binding.unbound(number, arguments, paths) == stray
