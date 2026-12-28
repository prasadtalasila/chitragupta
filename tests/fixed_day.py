from datetime import date

DAY = "2026-12-14"


class _Day(date):
    @classmethod
    def today(cls):
        return date.fromisoformat(DAY)


def fix_day(monkeypatch, *modules):
    for module in modules:
        monkeypatch.setattr(module, "date", _Day)
