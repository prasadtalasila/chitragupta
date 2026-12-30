"""The harness session a command runs in, as the authorship journal names it."""

import os
from collections.abc import Mapping

from chitragupta.core import config
from chitragupta.core.tokens import _session

Where = tuple[str, str]


def run_session(environ: Mapping[str, str] | None = None) -> Where | None:
    found = _session.current(os.environ if environ is None else environ, config.PROJECT_ROOT)
    return None if found is None else (found.harness, found.id)
