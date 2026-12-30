import importlib
import pkgutil
import re
import typing
from pathlib import Path

from chitragupta import webapp
from chitragupta.core import results
from chitragupta.core.refusals import Conflict

CLIENT = Path(__file__).parents[2] / "frontend" / "src" / "api" / "client.ts"


def _every(cls):
    for sub in cls.__subclasses__():
        yield sub
        yield from _every(sub)


def _webapps_conflicts():
    for found in pkgutil.walk_packages(webapp.__path__, "chitragupta.webapp."):
        importlib.import_module(found.name)
    return {c.REASON for c in _every(Conflict) if c.__module__.startswith("chitragupta.webapp.")}


def _the_pages_conflicts():
    (listed,) = re.findall(r"const CONFLICTS\b[^=]*= \[([^\]]*)\]", CLIENT.read_text("utf-8"))
    return set(re.findall(r'"(\w+)"', listed))


def test_the_page_takes_every_conflict_the_webapp_raises_for_one():
    assert _the_pages_conflicts() == _webapps_conflicts() | {"conflict"}


def test_a_route_may_carry_exactly_the_cores_reasons_and_the_webapps_conflicts():
    own = set(typing.get_args(results.RouteReason)) - set(typing.get_args(results.Reason))
    assert own == _webapps_conflicts() - {"conflict"}
