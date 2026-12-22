import argparse
import importlib

import pytest

from chitragupta.cli.review import _emit
from chitragupta.core import install

SPLIT = ["provenance", "coverage", "uncited", "synthesis", "quotation", "union", "support"]


@pytest.mark.parametrize("aid", [*SPLIT, "figure", "digest", "verbatim", "agenda"])
def test_formats_help_names_the_engine_a_pdf_render_runs(aid):
    parser = importlib.import_module(f"chitragupta.cli.review.{aid}").build_parser()
    if aid == "verbatim":
        modes = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
        parser = modes.choices["scan"]
    action = next(a for a in parser._actions if "--formats" in a.option_strings)
    assert action.help == _emit.FORMATS_HELP
    assert action.default == (None if aid == "verbatim" else "md,tex,pdf")


def test_the_shared_help_says_lualatex_and_how_to_install_it():
    assert "LuaLaTeX" in _emit.FORMATS_HELP and "pdflatex" not in _emit.FORMATS_HELP
    assert install.remedy("os-deps") in _emit.FORMATS_HELP
