"""The split `dossier` writes: each builds in the core; `_dossier_run` prints it."""

import argparse
from collections.abc import Callable, Iterator, Mapping
from typing import Any

from chitragupta.cli.draft import _dossier_lines
from chitragupta.cli.draft._dossier_archive import (
    export_lines,
    list_lines,
    render_export,
    render_list,
    render_restore,
    render_rollback,
    restore_lines,
    rollback_lines,
)
from chitragupta.cli.draft._dossier_citekeys import (
    apply_renames_lines,
    prune_lines,
    render_apply_renames,
    render_prune,
)
from chitragupta.cli.draft._dossier_scope import (
    init_lines,
    mark_revision_lines,
    render_init,
    render_mark_revision,
    render_set_language,
    render_stamp,
    set_language_lines,
    stamp_lines,
)
from chitragupta.cli.draft._dossier_declare_author import (
    declare_author_lines,
    render_declare_author,
)
from chitragupta.cli.draft._dossier_points import points_lines, render_points
from chitragupta.cli.draft._dossier_stage import render_stage, stage_lines
from chitragupta.cli.draft._dossier_style import render_style, style_lines
from chitragupta.cli.draft._dossier_skeleton import render_skeleton, skeleton_lines
from chitragupta.core.draft.dossier import DossierError, build_dossier_list
from chitragupta.core.draft.dossier._archive import build_dossier_export, build_dossier_restore
from chitragupta.core.draft.dossier._declare_author import build_dossier_declare_author
from chitragupta.core.draft.dossier._init_style import build_dossier_init
from chitragupta.core.draft.dossier._draft_fingerprint import build_dossier_stamp
from chitragupta.core.draft.dossier._language import build_dossier_set_language
from chitragupta.core.draft.dossier._points_command import build_dossier_points
from chitragupta.core.draft.dossier._prune import build_dossier_prune
from chitragupta.core.draft.dossier._renames import (
    NOT_YET_PRINTED as RENAMES_NOT_YET_PRINTED,
    build_dossier_apply_renames,
)
from chitragupta.core.draft.dossier._retrieval import build_dossier_mark_revision
from chitragupta.core.draft.dossier._rollback import build_dossier_rollback
from chitragupta.core.draft.dossier._skeleton import build_dossier_skeleton
from chitragupta.core.draft.dossier._stage_command import build_dossier_stage
from chitragupta.core.draft.dossier._style import build_dossier_style
from chitragupta.core.refusals import Conflict, NotFound, Refusal, UsageRefused

BUILDS = {  # pylint: disable=invalid-name
    "init": build_dossier_init,
    "mark-revision": build_dossier_mark_revision,
    "apply-renames": build_dossier_apply_renames,
    "stamp": build_dossier_stamp,
    "prune": build_dossier_prune,
    "set-language": build_dossier_set_language,
    "list": build_dossier_list,
    "export": build_dossier_export,
    "restore": build_dossier_restore,
    "rollback": build_dossier_rollback,
    "style": build_dossier_style,
    "skeleton": build_dossier_skeleton,
    "declare-author": build_dossier_declare_author,
    "points": build_dossier_points,
    "stage": build_dossier_stage,
}

RENDERS = {  # pylint: disable=invalid-name
    "init": render_init,
    "mark-revision": render_mark_revision,
    "apply-renames": render_apply_renames,
    "stamp": render_stamp,
    "prune": render_prune,
    "set-language": render_set_language,
    "list": render_list,
    "export": render_export,
    "restore": render_restore,
    "rollback": render_rollback,
    "style": render_style,
    "skeleton": render_skeleton,
    "declare-author": render_declare_author,
    "points": render_points,
    "stage": render_stage,
}

LINES: dict[str, Callable[[Any], Iterator[_dossier_lines.Line]]] = {
    "init": init_lines,
    "mark-revision": mark_revision_lines,
    "apply-renames": apply_renames_lines,
    "stamp": stamp_lines,
    "prune": prune_lines,
    "set-language": set_language_lines,
    "list": list_lines,
    "export": export_lines,
    "restore": restore_lines,
    "rollback": rollback_lines,
    "style": style_lines,
    "skeleton": skeleton_lines,
    "declare-author": declare_author_lines,
    "points": points_lines,
    "stage": stage_lines,
}


def _init(a: argparse.Namespace) -> Mapping[str, Any]:
    return build_dossier_init(
        a.draft,
        a.genre,
        outline=a.outline,
        style_from=a.style_from,
        figure_conventions=a.figure_conventions,
        title=a.title,
        topic=a.topic,
        prepare=a.prepare,
        style_like=a.style_like,
        skeleton=a.skeleton,
    )


ARGS: dict[str, Callable[[argparse.Namespace], Mapping[str, Any]]] = {
    "init": _init,
    "mark-revision": lambda a: build_dossier_mark_revision(a.draft, a.label),
    "apply-renames": lambda a: build_dossier_apply_renames(a.draft),
    "stamp": lambda a: build_dossier_stamp(a.draft),
    "prune": lambda a: build_dossier_prune(a.draft, a.citekey, apply=a.apply),
    "set-language": lambda a: build_dossier_set_language(a.draft, a.language),
    "list": lambda _a: build_dossier_list(),
    "export": lambda a: build_dossier_export(
        a.names, out=a.out, with_rendered=a.with_rendered, at=a.at
    ),
    "restore": lambda a: build_dossier_restore(a.archive, force=a.force),
    "rollback": lambda a: build_dossier_rollback(a.draft, a.version, force=a.force),
    "style": lambda a: build_dossier_style(a.draft, from_spec=a.from_spec, check=a.check),
    "skeleton": lambda a: build_dossier_skeleton(a.draft),
    "declare-author": lambda a: build_dossier_declare_author(
        a.draft, a.author, at=a.at, unrecorded=a.unrecorded
    ),
    "points": lambda a: build_dossier_points(a.draft, sum(a.settle or [], [])),
    "stage": lambda a: build_dossier_stage(a.draft, a.stage),
}

NOT_YET_PRINTED = {"apply-renames": RENAMES_NOT_YET_PRINTED}

_ERROR = ("[error] ", "stderr")
# `stamp` and `prune` print their own refusals on stdout, `set-language`
# indented on stderr; everything else as the dossier dispatcher did.
REFUSALS: dict[str, dict[type[Refusal], tuple[str, str]]] = {
    "init": {DossierError: _ERROR, UsageRefused: _ERROR, Conflict: _ERROR},
    "mark-revision": {DossierError: _ERROR},
    "apply-renames": {DossierError: _ERROR},
    "stamp": {NotFound: ("", "stdout"), DossierError: _ERROR, Conflict: _ERROR},
    "prune": {NotFound: ("", "stdout"), DossierError: _ERROR},
    "set-language": {DossierError: _ERROR, Refusal: ("  ", "stderr")},
    "list": {},
    "export": {Refusal: _ERROR},
    "restore": {NotFound: ("", "stderr"), DossierError: _ERROR, Conflict: _ERROR},
    "rollback": {Refusal: _ERROR},
    "style": {DossierError: _ERROR, UsageRefused: _ERROR},
    "skeleton": {NotFound: _ERROR, Conflict: _ERROR, DossierError: _ERROR},
    "declare-author": {Refusal: _ERROR},
    "points": {Refusal: _ERROR},
    "stage": {Refusal: _ERROR},
}
