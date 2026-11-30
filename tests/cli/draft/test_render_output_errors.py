import subprocess

import pytest

from chitragupta.cli.draft import render as _cli
from chitragupta.core.draft import render_output
from chitragupta.core.draft.render_output._failures import RENDER_FAILURES
from tests.conftest import content_draft


def _instance(failure):
    if failure is subprocess.CalledProcessError:
        return failure(1, ["pandoc"], stderr="pandoc said no")
    return failure("render refused")


class TestRenderFailures:
    @pytest.mark.parametrize("failure", RENDER_FAILURES, ids=lambda c: c.__name__)
    def test_the_cli_reports_every_render_failure_without_a_traceback(
        self, isolated_config, monkeypatch, capsys, failure
    ):
        def _fail(*a, **k):
            raise _instance(failure)

        monkeypatch.setattr(render_output, "render", _fail)
        draft = content_draft(isolated_config, "draft.md")
        draft.write_text("text\n")
        assert _cli.main([str(draft), "--format", "tex"]) == 1
        assert capsys.readouterr().out.startswith(("[error]", "[missing-binary]"))
