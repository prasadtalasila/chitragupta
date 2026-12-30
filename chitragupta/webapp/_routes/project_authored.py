"""The other tier-4 routes. Every path from the browser is confined; a figure path must sit in a
`figures/`.
"""

from pathlib import Path, PurePosixPath
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, Field, StringConstraints

from chitragupta.core import config, review
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.dossier.archive import (
    a_draft,
    build_dossier_restore,
    restore,
    restore_targets,
    will_save,
)
from chitragupta.core.draft.tldr import build_tldr_write, sidecar_path
from chitragupta.core.figure._commands import build_figure_new, build_figure_sync
from chitragupta.core.figure._layout import layout_names
from chitragupta.core.printable import printable
from chitragupta.core.refusals import OutsideProject
from chitragupta.core.review.agenda import build_agenda
from chitragupta.core.review.agenda._accept import accepted_path
from chitragupta.core.review.citation_coverage import build_coverage
from chitragupta.webapp._paths import DRAFTS, confined
from chitragupta.webapp._routes._authored import AuthoredRoute, Confirmation, dossier_files, said
from chitragupta.webapp._routes._reads import MAX_ITEMS, Some, Text
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.draft_authored import DraftPath
from chitragupta.webapp._routes.output_files import root_archive

MAX_SUMMARY = 4_000
FIGURES = "figures"

Layout = Literal[tuple(layout_names())]  # type: ignore[valid-type]
Name = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")]


def _in_figures(value: str) -> str:
    if Path(value).parent.name != FIGURES:
        raise ValueError(f"`{value}` is not a file in a `figures/` directory.")
    return value


FigurePath = Annotated[Text, AfterValidator(_in_figures)]


class Restore(Body):
    archive: Text


class Summary(Body):
    citekey: Text
    summary: Annotated[str, StringConstraints(min_length=1, max_length=MAX_SUMMARY)]


class AgendaAccept(Body):
    draft: DraftPath
    accept: Some


class AgendaUnaccept(Body):
    draft: DraftPath
    unaccept: Some


class CoverageReject(Body):
    draft: DraftPath
    reject: Text
    reason: Text | None = None


class CoverageUnreject(Body):
    draft: DraftPath
    unreject: Text


class FigureSync(Body):
    paths: Annotated[tuple[FigurePath, ...], Field(min_length=1, max_length=MAX_ITEMS)]


class FigureNew(Body):
    figures_dir: Text
    name: Name
    layout: Layout


def _archive(body: Restore) -> str:
    found = root_archive(body.archive)
    if found is None:
        raise OutsideProject("`archive` is not a drafts-*.tar.gz in the project root.")
    return found


def _planned(arguments: dict[str, Any]) -> list[Path]:
    # By the names alone: this runs on the core thread, before a confirmation's own process.
    archive = Path(arguments["archive"])
    return [archive, *restore_targets(archive)]


def _overwritten_drafts(arguments: dict[str, Any]) -> tuple[str, ...]:
    drafts_dir = config.DRAFTS_DIR.resolve()
    return tuple(
        str(target)
        for target in restore_targets(Path(arguments["archive"]))
        if target.exists()
        and target.resolve().is_relative_to(drafts_dir)
        and a_draft(PurePosixPath(target.relative_to(config.CONTENT_DIR)))
    )


def _restore_said(arguments: dict[str, Any]) -> Confirmation:
    plan = restore(Path(arguments["archive"]), snapshots=True)
    joined = " Authorship journals keep every line they have here." if plan.joined else ""
    lines = [will_save(plan.save)] if plan.save else []
    lines += [f"It overwrites {printable(draft_relpath(target))}." for target in plan.overwrite]
    return Confirmation(
        "Restore over the drafts?",
        f"This unpacks `{arguments['archive']}` under content/: {len(plan.new)} new files and "
        f"{len(plan.overwrite)} overwritten.{joined}",
        tuple(lines),
    )


def _figures_dir(value: str) -> str:
    found = confined(value, "figures_dir", DRAFTS)
    if Path(found).name != FIGURES:
        raise OutsideProject("`figures_dir` is not a `figures/` directory under content/drafts/.")
    return found


def _agenda(body: AgendaAccept) -> dict[str, Any]:
    draft = Path(confined(body.draft, "draft", DRAFTS))
    return {"draft": draft, "accept": list(body.accept), "formats": list(review.FORMATS)}


def _unaccept(body: AgendaUnaccept) -> dict[str, Any]:
    draft = Path(confined(body.draft, "draft", DRAFTS))
    return {"draft": draft, "unaccept": list(body.unaccept), "formats": list(review.FORMATS)}


def _reject(body: CoverageReject) -> dict[str, Any]:
    draft = Path(confined(body.draft, "draft", DRAFTS))
    return {"draft": draft, "queries": [], "reject": body.reject, "reason": body.reason}


def _unreject(body: CoverageUnreject) -> dict[str, Any]:
    draft = Path(confined(body.draft, "draft", DRAFTS))
    return {"draft": draft, "queries": [], "unreject": body.unreject}


def _rejected_watch(arguments: dict[str, Any]) -> list[Path]:
    draft = arguments["draft"]
    return [*dossier_files(str(draft)), review.report_path(draft, "coverage", "json")]


def _named_draft(arguments: dict[str, Any]) -> tuple[str, ...]:
    return (str(arguments["draft"]),)


def _figure_folders(arguments: dict[str, Any]) -> tuple[str, ...]:
    return tuple(str(path.parent) for path in arguments["paths"])


def _agenda_watch(arguments: dict[str, Any]) -> list[Path]:
    draft = arguments["draft"]
    return [
        *dossier_files(str(draft)),
        accepted_path(draft),
        review.report_path(draft, "agenda", "json"),
    ]


ROUTES = (
    AuthoredRoute(
        "/api/draft/dossier/restore/force",
        32,
        Restore,
        build_dossier_restore,
        lambda b: {"archive": _archive(b), "force": True, "snapshots": True},
        _restore_said,
        _planned,
        _overwritten_drafts,
        _overwritten_drafts,
        slow_confirm=True,
        label="Restore",
    ),
    AuthoredRoute(
        "/api/draft/tldr/write",
        56,
        Summary,
        build_tldr_write,
        lambda b: {"citekey": b.citekey, "summary": b.summary},
        said(
            "Write the summary?",
            "This records your summary of {citekey}, replacing any summary it had.",
        ),
        lambda arguments: [sidecar_path(arguments["citekey"])],
        label=None,
    ),
    AuthoredRoute(
        "/api/review/agenda/accept",
        83,
        AgendaAccept,
        build_agenda,
        _agenda,
        lambda arguments: Confirmation(
            "Accept these findings?",
            f"This records that you accepted {', '.join(arguments['accept'])} on "
            f"`{arguments['draft']}`, so the agenda stops raising them, and files it again.",
        ),
        _agenda_watch,
        label="Accept findings",
    ),
    AuthoredRoute(
        "/api/review/agenda/unaccept",
        123,
        AgendaUnaccept,
        build_agenda,
        _unaccept,
        lambda arguments: Confirmation(
            "Un-accept these findings?",
            f"This removes {', '.join(arguments['unaccept'])} from the acceptance record of "
            f"`{arguments['draft']}`, so the agenda raises them again, and files it again.",
        ),
        _agenda_watch,
        label="Un-accept findings",
    ),
    AuthoredRoute(
        "/api/review/coverage/reject",
        126,
        CoverageReject,
        build_coverage,
        _reject,
        lambda arguments: Confirmation(
            "Reject this paper?",
            f"This records in rejected.md that {arguments['reject']} was considered and left "
            f"out of `{arguments['draft']}`. The draft is not changed.",
        ),
        _rejected_watch,
        writes=_named_draft,
        label="Reject the paper",
    ),
    AuthoredRoute(
        "/api/review/coverage/unreject",
        127,
        CoverageUnreject,
        build_coverage,
        _unreject,
        lambda arguments: Confirmation(
            "Unreject this paper?",
            f"This removes the rejected.md row the cards wrote for {arguments['unreject']} on "
            f"`{arguments['draft']}`, so it shows as a candidate again.",
        ),
        _rejected_watch,
        writes=_named_draft,
        label="Unreject the paper",
    ),
    AuthoredRoute(
        "/api/figure/sync/write",
        91,
        FigureSync,
        build_figure_sync,
        lambda b: {
            "paths": [Path(confined(path, "paths", DRAFTS)) for path in b.paths],
            "check": False,
        },
        lambda arguments: Confirmation(
            "Sync the figures?",
            "This rewrites the house block in "
            + ", ".join(f"`{path}`" for path in arguments["paths"])
            + " from the house style.",
        ),
        lambda arguments: list(arguments["paths"]),
        writes=_figure_folders,
        label="Sync the figures",
    ),
    AuthoredRoute(
        "/api/figure/new",
        93,
        FigureNew,
        build_figure_new,
        lambda b: {
            "figures_dir": Path(_figures_dir(b.figures_dir)),
            "name": b.name,
            "layout": b.layout,
        },
        said(
            "Draw a new figure?",
            "This writes `{name}` from the {layout} scaffold in `{figures_dir}`.",
        ),
        lambda arguments: [
            arguments["figures_dir"] / f"{arguments['name']}{suffix}" for suffix in (".tex", ".txt")
        ],
        writes=lambda arguments: (str(arguments["figures_dir"]),),
        label="Draw the figure",
    ),
)
