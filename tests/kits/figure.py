import struct
import subprocess
from pathlib import Path

import pytest

from chitragupta.core import config
from tests.conftest import content_draft, REPO_ROOT
from tests.substitutes import look_draft_run, look_run


ASCII_FIGURE = (
    "  +-------+  read   +--------+\n"
    "  | model | ------> | solver |\n"
    "  +-------+         +--------+\n"
)


TIKZ_FIGURE = "\\begin{tikzpicture}\\draw[blue] (0,0) circle (1);\\end{tikzpicture}\n"


MARKED_MD = "Before.\n\n<!-- figure: figures/fig1 -->\n\nAfter.\n"


MARKED_INPUT = "Before.\n\n\\input{figures/fig1.tex}\n%figure: figures/fig1\n\nAfter.\n"


CAPTIONED_MD = "Before.\n\n<!-- figure: figures/fig1 -->\nOne reading path.\n\nAfter.\n"


@pytest.fixture
def figures(tmp_path):
    directory = tmp_path / "drafts" / "topic" / "figures"
    directory.mkdir(parents=True)
    return directory


def figure_pair(draft_dir, name="fig1"):
    (draft_dir / "figures").mkdir(parents=True, exist_ok=True)
    (draft_dir / "figures" / f"{name}.tex").write_text(TIKZ_FIGURE)
    (draft_dir / "figures" / f"{name}.txt").write_text(ASCII_FIGURE)
    return draft_dir


LOOK_DESTS = (
    "Page  Destination                 Name\n"
    '   3 [ XYZ  103  609 null      ] "cgfig:figures/flow"\n'
)


@pytest.fixture
def looked_draft(isolated_config):
    path = content_draft(isolated_config, "drafts/rag/survey.md")
    (path.parent / "figures").mkdir()
    for name in ("flow", "stack"):
        (path.parent / "figures" / f"{name}.tex").write_text(
            "\\begin{tikzpicture}\\end{tikzpicture}"
        )
    path.write_text(
        "Text.\n\n<!-- figure: figures/flow -->\n\n<!-- figure: figures/stack -->\n\n"
        "<!-- figure: figures/absent -->\n",
        encoding="utf-8",
    )
    return path


def rendered(*parts: str) -> Path:
    return config.RENDERED_DIR.joinpath(*parts)


def fake_look(figure: Path, out_dir: Path | None = None):
    from chitragupta.core.figure._look import Look

    out = out_dir or rendered("rag", "figures")
    return Look(
        out / f"{figure.stem}.look.pdf",
        out / f"{figure.stem}.look.png",
        out / f"{figure.stem}.look.json",
        "wrote",
        431.0,
        180.0,
        452.97,
        (1804, 758),
    )


class Poppler:
    def __init__(self, dests=LOOK_DESTS, info_code=0, raster_code=0):
        self.dests, self.info_code, self.raster_code = dests, info_code, raster_code
        self.calls: list[list[str]] = []

    def __call__(self, cmd, **_kwargs):
        self.calls.append(cmd)
        if cmd[0] == "pdfinfo":
            return subprocess.CompletedProcess(cmd, self.info_code, stdout=self.dests, stderr="")
        if self.raster_code:
            return subprocess.CompletedProcess(
                cmd, self.raster_code, stdout="", stderr="bad page\n"
            )
        Path(f"{cmd[-1]}.png").write_bytes(png_bytes(2480, 3508))
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")


@pytest.fixture
def look_tools(monkeypatch):
    present = {"pdftoppm", "pdfinfo"}
    from chitragupta.core.figure import _look_draft

    monkeypatch.setattr(
        _look_draft.programs, "resolve_program", lambda n: n if n in present else None
    )
    monkeypatch.setattr(_look_draft.programs, "require_program", lambda n: n)
    monkeypatch.setattr(_look_draft, "look", fake_look)
    poppler = Poppler()
    look_draft_run(monkeypatch, poppler)
    return present, poppler


def refusing(exc):
    def refuse(*_args, **_kwargs):
        raise exc

    return refuse


FIGURE_CHECK_FIXTURES = REPO_ROOT / "tests" / "fixtures" / "figure" / "check"


ONE_PICTURE = "\\begin{tikzpicture}[cg]\n\\node[cgbox] (a) {A};\n\\end{tikzpicture}%\n"


ONE_TWIN = "+---+\n| A |\n+---+\n"


NARROW_FIGURE = (FIGURE_CHECK_FIXTURES / "narrow.tex").read_text(encoding="utf-8")


TIKZ_SCAFFOLDS = config.shipped("assets", "tikz")


FIGURE_PICTURE = (
    "\\usetikzlibrary{arrows.meta,positioning,fit,backgrounds,calc,shadows.blur}%\n"
    "\\begin{tikzpicture}[cg]\n"
    "  \\node[cgbox] (a) {\\cglab{Parse}{text out}};\n"
    "\\end{tikzpicture}%\n"
)


def png_bytes(width: int, height: int) -> bytes:
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", width, height)


def write_figure(path: Path, text: str) -> Path:
    path.write_bytes(text.encode("utf-8"))
    return path


def measured_figure(width=300.0, input_width=None, **fields):
    from chitragupta.core.tikz import BBOX_NAME, Drawn, FigureResult

    boxes = {"a": (0.0, 0.0, 10.0, 10.0), BBOX_NAME: (0.0, 0.0, width, 12.0)}
    fields.setdefault("declared", ["a"])
    fields.setdefault("drawn", Drawn())
    return FigureResult(
        path=Path("fig.tex"),
        boxes=boxes,
        input_width=width if input_width is None else input_width,
        **fields,
    )


class FakeTeX:
    def __init__(self, width=431.0, height=150.0, depth=30.0, failure=None):
        self.width, self.height, self.depth, self.failure = width, height, depth, failure
        self.calls: list[list[str]] = []

    def __call__(self, cmd, cwd=None, **_kwargs):
        self.calls.append(cmd)
        if Path(cmd[0]).name.startswith("lualatex"):
            if self.failure:
                return subprocess.CompletedProcess(cmd, 1, stdout=self.failure, stderr="")
            (Path(cwd) / "look.pdf").write_bytes(b"%PDF-fake")
            line = f"CGLOOK {self.width}pt {self.height}pt {self.depth}pt 452.9679pt\n"
            return subprocess.CompletedProcess(cmd, 0, stdout=line, stderr="")
        (Path(cwd) / f"{cmd[-1]}.png").write_bytes(png_bytes(1804, 758))
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    @property
    def compiles(self) -> int:
        return sum(Path(cmd[0]).name.startswith("lualatex") for cmd in self.calls)


@pytest.fixture
def fake_tex(monkeypatch):
    from chitragupta.core.figure import _look

    tex = FakeTeX()
    look_run(monkeypatch, tex)
    monkeypatch.setattr(_look.programs, "require_program", lambda name: name)
    return tex


@pytest.fixture
def look_flow(isolated_config):
    path = config.DRAFTS_DIR / "rag" / "figures" / "flow.tex"
    path.parent.mkdir(parents=True)
    path.write_text(NARROW_FIGURE, encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def house():
    from chitragupta.core import figure

    return figure.load_house()


@pytest.fixture
def with_twin(tmp_path, monkeypatch):
    from chitragupta.core.figure import _new

    directory = tmp_path / "scaffolds"
    directory.mkdir()
    (directory / "pipeline.tex").write_bytes((TIKZ_SCAFFOLDS / "pipeline.tex").read_bytes())
    (directory / "pipeline.txt").write_text("[ Parse ] --> [ Index ]\n", encoding="utf-8")
    monkeypatch.setattr(_new, "SCAFFOLD_DIR", directory)
    return directory


@pytest.fixture
def without_twin(tmp_path, monkeypatch):
    from chitragupta.core.figure import _new

    directory = tmp_path / "scaffolds"
    directory.mkdir()
    (directory / "zoned-spine.tex").write_bytes((TIKZ_SCAFFOLDS / "zoned-spine.tex").read_bytes())
    monkeypatch.setattr(_new, "SCAFFOLD_DIR", directory)
    return directory


@pytest.fixture
def tex_launches(monkeypatch):
    from chitragupta.core import tex_engine

    real, seen = tex_engine.run, []

    def spy(program, args, **kwargs):
        seen.append((Path(program).name, list(args), kwargs))
        return real(program, args, **kwargs)

    monkeypatch.setattr(tex_engine, "run", spy)
    return seen
