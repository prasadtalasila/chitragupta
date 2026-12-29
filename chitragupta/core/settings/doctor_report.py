"""`doctor`'s checks, read from a child: some of them load the configuration."""

import json
import os
from pathlib import Path

from chitragupta.core.settings import child

COMMAND = ("-m", "chitragupta", "doctor", "--json")


def run(root: Path) -> list[dict[str, str]]:
    result = child.run(root, COMMAND, os.environ, {})
    try:
        return json.loads(result.stdout)["checks"]
    except (ValueError, KeyError):
        said = (result.stderr.strip() or "doctor gave no answer").splitlines()
        return [{"tag": "error", "message": said[-1]}]
