"""`[author].id`: the name a person goes by in the authorship journal."""

import re

from chitragupta.core import config_load

_AUTHOR_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")
# An id is a file name and shares its journal with run ids, so report row names, run id shapes and
# Windows' reserved names are refused.
_NOT_AN_AUTHOR = re.compile(
    r"agents|declared|r[0-9a-f]{12}|snapshot-.*|con|prn|aux|nul|(com|lpt)[0-9]"
)


def is_author_id(name: object) -> bool:
    return (
        isinstance(name, str)
        and _AUTHOR_ID.fullmatch(name) is not None
        and _NOT_AN_AUTHOR.fullmatch(name) is None
    )


def get_author_id(env_var: str, *toml_path: str, default: str) -> str:
    raw = config_load._get(env_var, *toml_path, default=default)
    if is_author_id(raw):
        return raw
    raise config_load.ConfigValueError(
        f"{'/'.join(toml_path)} (or {env_var}) must be lowercase letters, digits and "
        f"hyphens, at most 32, and not a reserved name; not {raw!r}."
    )
