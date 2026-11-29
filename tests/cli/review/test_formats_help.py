import importlib

import pytest

from chitragupta.cli.review import _emit
from chitragupta.core.review import _emit as core_emit


@pytest.mark.parametrize("aid", ["provenance", "coverage", "uncited", "synthesis"])
def test_formats_help_names_the_engine_a_pdf_render_runs(aid):
    parser = importlib.import_module(f"chitragupta.cli.review.{aid}").build_parser()
    action = next(a for a in parser._actions if "--formats" in a.option_strings)
    assert action.help == _emit.FORMATS_HELP == core_emit.FORMATS_HELP
    assert action.default == "md,tex,pdf"
