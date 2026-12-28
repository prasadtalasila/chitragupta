import datetime as clock
import sys
from types import ModuleType, SimpleNamespace

DAY = "2026-12-14"


class _Day(clock.date):
    @classmethod
    def today(cls):
        return clock.date.fromisoformat(DAY)


class _Moment(clock.datetime):
    @classmethod
    def now(cls, tz=None):
        return clock.datetime.fromisoformat(f"{DAY}T10:00:00").replace(tzinfo=tz)


def fix_day(monkeypatch, *modules):
    for module in modules:
        found = vars(module).get("date")
        if isinstance(found, type) and issubclass(found, clock.date):
            monkeypatch.setattr(module, "date", _Day)
        if isinstance(vars(module).get("datetime"), ModuleType):
            monkeypatch.setattr(
                module, "datetime", SimpleNamespace(**{**vars(clock), "date": _Day})
            )


def fix_moment(monkeypatch, module):
    monkeypatch.setattr(module, "datetime", _Moment)


# For tests that compare what two runs wrote: midnight between them would give each its own date.
def fix_every_day(monkeypatch):
    fix_day(
        monkeypatch,
        *(m for name, m in list(sys.modules.items()) if name.startswith("chitragupta.")),
    )
