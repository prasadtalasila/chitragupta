"""`corpus discover --app DIR`: the topic graph as an interactive app.

A directory because the interaction layer ships verbatim from
`assets/webapp/` and only `data.js` is derived. It opens from file://
with no server: the payload is a JS assignment, since fetch() of local
JSON is blocked there. `_graph.build_topic_graph` does the join, so it cannot
disagree with `--json`; `_graph` adds `origin` on top.
"""

import json
import shutil
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.corpus.discover import _graph, _origin

# A copy list, not load order (index.html decides). Split into several
# files so all but the wiring is testable without a browser (node
# --test); browser_smoke.test.js drives the rest headless.
APP_FILES = (
    "index.html",
    "style.css",
    "payload.js",
    "absence.js",
    "graph.js",
    "ego.js",
    "families.js",
    "panel.js",
    "cy_style.js",
    "search.js",
    "pickers.js",
    "canvas.js",
    "sidepanel.js",
    "app.js",
    "vendor/cytoscape.min.js",
    "vendor/README.md",
)

DATA_PREFIX = "window.CHITRAGUPTA_TOPICS = "


def write_app(path: str, origins: "set | None" = None) -> str:
    """Build the payload from the artefacts on disk and write the app
    directory: assets/webapp/ copied verbatim, plus data.js. Raises
    `_data.MissingArtefact` like the terminal views; OSError is the
    caller's to translate. `origins` filters what ships, not what is drawn."""
    return write_app_dir(path, _graph.topic_graph_of(origins or set(_origin.CLASSES)))


def write_app_dir(path: str, payload: dict) -> str:
    """Write an already-built payload out as the app directory; separate
    so browser_smoke.test.js can export a hand-built payload the same way."""
    target = Path(path)
    (target / "vendor").mkdir(parents=True, exist_ok=True)
    for name in APP_FILES:
        shutil.copyfile(config.shipped("assets", "webapp", *name.split("/")), target / name)
    # `<` escaped so no label can close the script tag (as `_page`).
    embedded = json.dumps(payload).replace("<", "\\u003c")
    (target / "data.js").write_text(f"{DATA_PREFIX}{embedded};\n", encoding="utf-8")
    return str(target)
