import pytest

from chitragupta.core import config
from chitragupta.core.draft.carry import Answers
from chitragupta.core.draft.carry.apply import apply_carry
from chitragupta.core.draft.carry.plan import Request, plan_carry
from chitragupta.core.draft.carry.undo import undo_carry
from tests.core.draft.carry.conftest import FIGURE, MATH_MD, extend
from tests.fixed_day import fix_every_day

TWO = "2. Keeping the twin true"
THREE = "3. Using the state stream"
FOUR = "4. Integrating with everything else"
FIVE = "5. Gaps"
OUTLINE = (
    "# Outline\n\n## 3. Using the state stream\n\nbrief: analytics\n\n"
    "## 4. Integrating with everything else\n\nbrief: integration\nqueries:\n- registry\n\n"
    "## 5. Gaps\n\nbrief: gaps\n"
)
REPORTED = (
    "selection",
    "position",
    "keys",
    "reopened",
    "files",
    "brought",
    "glossary",
    "math",
    "outline",
    "choices",
    "warnings",
    "checklist",
    "citations",
)


@pytest.fixture(autouse=True)
def _one_day(monkeypatch):
    fix_every_day(monkeypatch)


def _crlf(raw):
    return raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")


def _mixed(raw):
    lines = raw.replace(b"\r\n", b"\n").split(b"\n")
    return (
        b"".join(line + (b"\r\n" if index % 2 else b"\n") for index, line in enumerate(lines[:-1]))
        + lines[-1]
    )


def _texts():
    for root in (config.DRAFTS_DIR, config.DOSSIERS_DIR):
        for path in sorted(root.rglob("*")):
            if path.is_file() and path.suffix != ".png":
                yield path


def _convert(convert, only=None):
    for path in [only] if only else _texts():
        path.write_bytes(convert(path.read_bytes()))


def _write(path, text):
    path.write_bytes(text.encode("utf-8"))


def _in_section(sample, heading, text):
    draft = sample.survey.read_text(encoding="utf-8")
    start = draft.index(f"## {heading}")
    end = draft.index("\n## ", start)
    _write(sample.survey, draft[:end] + "\n\n" + text.rstrip("\n") + draft[end:])


def _line_of(path, needle):
    lines = path.read_text(encoding="utf-8").splitlines()
    return next(number for number, line in enumerate(lines, 1) if needle in line)


def _figure_across(sample, elsewhere):
    return sample.survey, elsewhere, Request(section=TWO)


def _reopening_move(sample, elsewhere):
    _write(sample.dossier(sample.survey) / "outline.md", OUTLINE)
    _write(sample.dossier(sample.chapter) / "outline.md", "# Outline\n\n## Summary\n\nbrief: x\n")
    return sample.survey, sample.chapter, Request(section=FOUR, move=True)


def _closure_move(sample, elsewhere):
    extend(sample)
    return sample.survey, sample.chapter, Request(section=TWO, move=True)


def _glossary_and_new_math(sample, elsewhere):
    extend(sample)
    return sample.survey, elsewhere, Request(section=FIVE)


def _math_after_target_rows(sample, elsewhere):
    extend(sample)
    held = MATH_MD.replace("| `t_r` | `t_r` |\n| `t_w` | `t_w` |\n", "| `x` | `x` |\n")
    held = held.replace("| `404` |\n", "| `500` |\n")
    _write(sample.dossier(sample.chapter) / "math.md", held.split("## Symbols")[0])
    return sample.survey, sample.chapter, Request(section=FIVE, move=True)


def _table_ref_left(sample, elsewhere):
    extend(sample)
    answers = Answers(refs=(("table strategies", "leave"),))
    return sample.survey, sample.chapter, Request(section=TWO, answers=answers)


def _table_ref_cut(sample, elsewhere):
    extend(sample)
    answers = Answers(on_ref="cut", on_left_ref="cut")
    return sample.survey, sample.chapter, Request(section=THREE, move=True, answers=answers)


def _blocks_after(sample, elsewhere):
    line = _line_of(sample.survey, "<!-- figure: figures/sync-loop -->")
    request = Request(blocks=f"{line}-{line + 2}", after="3.2 Definitions")
    return sample.survey, sample.chapter, request


def _blocks_before(sample, elsewhere):
    line = _line_of(sample.survey, "## 4. Integrating")
    return sample.survey, elsewhere, Request(blocks=f"{line - 1}-{line + 3}", before="Summary")


def _figure_shown(sample, elsewhere):
    text = sample.chapter.read_text(encoding="utf-8")
    _write(sample.chapter, text.replace("## Summary", FIGURE + "\n## Summary"))
    return sample.survey, sample.chapter, Request(section=TWO, move=True)


def _renamed_figure(sample, elsewhere):
    figures = elsewhere.parent / "figures"
    figures.mkdir()
    _write(figures / "sync-loop.tex", "% other\n")
    _in_section(sample, TWO, "See <!-- figureref: sync-loop -->.\n")
    return sample.survey, elsewhere, Request(section=TWO)


def _equation_renamed(sample, elsewhere):
    extend(sample)
    text = elsewhere.read_text(encoding="utf-8")
    equation = "<!-- equation: staleness -->\n<!-- math -->\n```\nq\n```\n"
    _write(elsewhere, text.replace("## Summary", equation + "\n## Summary"))
    _in_section(sample, FIVE, "Read <!-- equationref: staleness -->.\n")
    return sample.survey, elsewhere, Request(section=FIVE)


SCENARIOS = [
    _figure_across,
    _reopening_move,
    _closure_move,
    _glossary_and_new_math,
    _math_after_target_rows,
    _table_ref_left,
    _table_ref_cut,
    _blocks_after,
    _blocks_before,
    _figure_shown,
    _renamed_figure,
    _equation_renamed,
]


def _same_report(found, expected):
    for name in REPORTED:
        assert getattr(found, name) == getattr(expected, name), name


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s.__name__.strip("_"))
def test_a_crlf_project_carries_exactly_as_its_lf_twin(sample, elsewhere, scenario):
    source, target, request = scenario(sample, elsewhere)
    expected = plan_carry(source, target, request)
    _convert(_crlf)
    found = plan_carry(source, target, request)
    _same_report(found, expected)
    assert found.text.encode() == _crlf(expected.text.encode())
    assert found.writes.keys() == expected.writes.keys()
    for path, raw in expected.writes.items():
        wanted = raw if path.suffix == ".png" else _crlf(raw)
        assert found.writes[path] == wanted, path
    assert found.created == expected.created
    assert {path: text.replace("\n", "\r\n") for path, text in expected.appends.items()} == (
        found.appends
    )


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: s.__name__.strip("_"))
def test_a_mixed_ending_source_carries_its_lines_as_written(sample, elsewhere, scenario):
    source, target, request = scenario(sample, elsewhere)
    expected = plan_carry(source, target, request)
    _convert(_mixed, source)
    found = plan_carry(source, target, request)
    _same_report(found, expected)
    assert found.text.replace("\r\n", "\n") == expected.text
    written = source.read_bytes().decode("utf-8").splitlines(keepends=True)
    bodies = {line.rstrip("\r\n") for line in written if line.strip()}
    carried = [line for line in found.text.splitlines(keepends=True) if line.strip()]
    assert any(line.endswith("\r\n") for line in carried)
    assert any(not line.endswith("\r\n") for line in carried)
    for line in carried:
        assert line in written or line.rstrip("\r\n") not in bodies, line
    for path, raw in expected.writes.items():
        assert found.writes[path].replace(b"\r\n", b"\n") == raw, path


def test_a_crlf_target_logs_each_draft_in_its_own_ending(sample):
    _convert(_crlf, sample.dossier(sample.chapter) / "revisions.md")
    apply_carry(plan_carry(sample.survey, sample.chapter, Request(section=FOUR, move=True)))
    theirs = (sample.dossier(sample.chapter) / "revisions.md").read_bytes()
    ours = (sample.dossier(sample.survey) / "revisions.md").read_bytes()
    assert b"\n" not in theirs.replace(b"\r\n", b"")
    assert b"carried in (move)" in theirs
    assert b"\r" not in ours and b"carried out (move)" in ours
    rejected = (sample.dossier(sample.chapter) / "rejected.md").read_bytes()
    assert b"sample_std_interop_2021" not in rejected


def test_undo_of_a_crlf_move_restores_the_bytes_and_reads_a_crlf_sibling(sample, elsewhere):
    _convert(_crlf)
    before = {path: path.read_bytes() for path in _texts()}
    applied = apply_carry(plan_carry(sample.survey, elsewhere, Request(section=TWO, move=True)))
    sibling = elsewhere.parent / "sibling.md"
    sibling.write_bytes(b"# Sibling\r\n\r\n<!-- figure: figures/sync-loop -->\r\n")
    undone = undo_carry(elsewhere, applied["carry"])
    assert undone["warnings"] == [
        "content/drafts/other-topic/figures/sync-loop.tex was deleted, and sibling.md uses it.",
        "content/drafts/other-topic/figures/sync-loop.txt was deleted, and sibling.md uses it.",
    ]
    logs = [sample.dossier(draft) / "revisions.md" for draft in (sample.survey, elsewhere)]
    for path, raw in before.items():
        if path in logs:
            assert path.read_bytes().startswith(raw) and b"undid carry" in path.read_bytes()
            assert b"\n" not in path.read_bytes().replace(b"\r\n", b"")
        else:
            assert path.read_bytes() == raw, path
