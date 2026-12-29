"""`dossier upkeep`'s parser and text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_command import BARE, Command, ERROR
from chitragupta.cli.draft._dossier_lines import Line, out
from chitragupta.cli.draft._dossier_outline_parsers import DRAFT_PATH_HELP, JSON_HELP
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier._upkeep import JOBS, DossierUpkeepPayload, build_dossier_upkeep
from chitragupta.core.refusals import NotFound, UsageRefused


def add_upkeep_parser(sub) -> None:
    p_upkeep = sub.add_parser(
        "upkeep",
        help="What there is to do to keep the dossier in step with the draft and the corpus",
    )
    p_upkeep.add_argument("draft", help=DRAFT_PATH_HELP)
    p_upkeep.add_argument(
        "--job", choices=list(JOBS), help="Only this job, with each thing it found"
    )
    p_upkeep.add_argument("--json", action="store_true", help=JSON_HELP)


def upkeep_lines(payload: DossierUpkeepPayload) -> Iterator[Line]:
    for job in payload["jobs"]:
        yield out(f"  {job['job']:<10}{job['said']}\n")
        for line in job["lines"]:
            yield out(f"      {line}\n")
        if job["found"] and job["blocked"]:
            yield out(f"      {job['blocked']}\n")


COMMANDS = {
    "upkeep": Command(
        build_dossier_upkeep,
        lambda a: build_dossier_upkeep(a.draft, job=a.job),
        upkeep_lines,
        {NotFound: BARE, UsageRefused: BARE, DossierError: ERROR},
    ),
}
