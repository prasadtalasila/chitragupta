"""The two views that write a file instead of printing one: `--html`
(one static page) and `--app` (the interactive directory).

One shared contract: nothing reaches stdout before the write, and a
failure is a refusal, so `cli/` prints it on stderr in both modes. Both
filter by `--origins` so an export contains what it says (#742).
"""

from chitragupta.core.corpus.discover import _app, _page
from chitragupta.core.corpus.discover._views import show
from chitragupta.core.refusals import Refusal


class ExportFailed(Refusal):
    pass


def app_view(args, origins: set) -> dict:
    try:
        written = _app.write_app(args.app, origins)
    except OSError as failure:
        raise ExportFailed(f"Could not write the app to {args.app}: {failure}") from failure
    return show({"view": "written", "written": written})


def html_view(args, origins: set) -> dict:
    try:
        written = _page.write_page(args.html, origins)
    except OSError as failure:
        raise ExportFailed(f"Could not write the page to {args.html}: {failure}") from failure
    return show({"view": "written", "written": written})
