"""Every `config.toml` setting. Imports nothing that loads the configuration."""

from chitragupta.core.refusals import Refusal
from chitragupta.core.settings import list_checks, list_core, list_enrich
from chitragupta.core.settings.spec import Kind, Setting

SETTINGS: tuple[Setting, ...] = (
    *list_core.SETTINGS,
    *list_checks.SETTINGS,
    *list_enrich.SETTINGS,
)
_BY_NAME = {setting.name: setting for setting in SETTINGS}

__all__ = ["SETTINGS", "Kind", "Setting", "by_name"]


def by_name(name: str) -> Setting:
    if name not in _BY_NAME:
        raise Refusal(f"no setting is named {name!r}; `chitragupta config list` names them all")
    return _BY_NAME[name]
