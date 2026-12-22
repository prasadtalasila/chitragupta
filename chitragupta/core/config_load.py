"""How a setting is read: the TOML load and the typed getters.

Split from `chitragupta/core/config.py` (#848), which keeps the settings.
Imports nothing from `chitragupta`, so it cannot join an import cycle.
`_toml` lives here because the getters read it from their own globals:
tests patch `config_load._toml`, and `config.py` calls `load()` on every
import, so `importlib.reload(config)` still re-reads the file.
"""

import math
import os
import re
import tomllib
from pathlib import Path
from typing import Any

_toml: dict = {}


def help_requested(argv: list[str]) -> bool:
    """Whether `argv` asks for `-h`/`--help` before any `--`.

    `gate` parses its own arguments and reads only its first one as help,
    so a later `--help` is a file name there: with no config.toml that gate
    must fail closed, never print OK on default settings.
    """
    flags = argv[1:]
    if "--" in flags:
        flags = flags[: flags.index("--")]
    verb = flags[1:] if flags[:1] == ["draft"] else flags
    if verb[:1] == ["gate"]:
        return [arg for arg in verb[1:] if arg != "--json"][:1] in (["-h"], ["--help"])
    return "-h" in flags or "--help" in flags


def is_checkout() -> bool:
    """A git checkout or editable install, as against an installed wheel,
    which ships `config.toml.example` but never `pyproject.toml`."""
    return (Path(__file__).resolve().parents[2] / "pyproject.toml").is_file()


class NoProjectError(FileNotFoundError):
    """No `config.toml` to read. `fix` is the clause the advice ends with,
    so a caller can name the same fix on its own line."""

    def __init__(self, config_path: Path, *, checkout: bool | None = None) -> None:
        checkout = is_checkout() if checkout is None else checkout
        if checkout:
            self.fix = "run `cp config.toml.example config.toml`"
            super().__init__(
                f"No config file at {config_path}. This repo tracks "
                "config.toml.example and gitignores config.toml, so a fresh clone "
                "has to make its own:\n"
                "    cp config.toml.example config.toml\n"
                "then edit it (parser backend, paths, worker count) to suit this "
                "host. Set the CONFIG_PATH env var to use a file somewhere else."
            )
            return
        self.fix = "run `chitragupta init`"
        super().__init__(
            f"No chitragupta project here ({_where(config_path)}). Run `chitragupta init` "
            "in your project folder first, or set CHITRAGUPTA_PROJECT to a project folder "
            "(CONFIG_PATH names a config file kept elsewhere)."
        )


def _where(config_path: Path) -> str:
    if os.environ.get("CONFIG_PATH"):
        return f"CONFIG_PATH names {config_path}, which does not exist"
    if os.environ.get("CHITRAGUPTA_PROJECT"):
        return f"CHITRAGUPTA_PROJECT names {config_path.parent}, which holds no config.toml"
    return f"no config.toml found from {Path.cwd()} upward"


def load(config_path: Path, *, missing_ok: bool = False) -> None:
    """Read `config_path` into `_toml`, the source every getter reads.

    A hard failure, not a fallback to config.toml.example: a host quietly
    running settings its owner never chose is worse than one that refuses
    to start. `missing_ok` is for `--help` alone, which runs nothing and so
    chooses nothing: the defaults stand and `_toml` is emptied.
    """
    global _toml
    try:
        with open(config_path, "rb") as handle:
            _toml = tomllib.load(handle)
    except FileNotFoundError as exc:
        if missing_ok:
            _toml = {}
            return
        raise NoProjectError(config_path) from exc


def _get(env_var: str, *toml_path: str, default: str = "") -> str:
    """A string setting. Raises if the TOML node is present with a
    non-string type instead of silently falling back to `default`."""
    raw = _raw_setting(env_var, toml_path)
    if raw is None:
        return default
    if not isinstance(raw, str):
        raise ValueError(f"{'/'.join(toml_path)} (or {env_var}) must be a string, not {raw!r}.")
    return raw


def _get_float(env_var: str, *toml_path: str, default: float) -> float:
    """A numeric setting. Raises if the TOML node is present with a
    non-numeric type."""
    raw = _raw_setting(env_var, toml_path)
    if raw is None:
        return default
    problem = f"{'/'.join(toml_path)} (or {env_var}) must be a number, not {raw!r}."
    if env_var in os.environ:
        try:
            return float(raw)
        except ValueError:
            raise ValueError(problem) from None
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError(problem)
    return float(raw)


def _get_int(env_var: str, *toml_path: str, default: int) -> int:
    """A whole-number setting, exact. Rejects a fractional value instead
    of silently truncating it (`min_tokens = 0.5` became 0).

    A string is parsed with `int()`, not `float()`: `"3.0"`/`"1e3"` are
    rejected and a large integer string never loses precision.
    """
    raw = _raw_setting(env_var, toml_path)
    if raw is None:
        return default
    problem = f"{'/'.join(toml_path)} (or {env_var}) must be a whole number, not {raw!r}."
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        raise ValueError(problem)
    if isinstance(raw, str):
        try:
            return int(raw.strip())
        except ValueError:
            raise ValueError(problem) from None
    if isinstance(raw, float):
        if not raw.is_integer():
            raise ValueError(problem)
        return int(raw)
    return raw


def _get_positive_int(env_var: str, *toml_path: str, default: int) -> int:
    """A whole number of at least 1, validated at load.

    Its settings size `embed_index.search()`'s stages, where a 0 fails as
    a quietly empty result rather than an error. `bool` is rejected
    because TOML `true` is an int subclass and would mean 1.
    """
    raw = _raw_setting(env_var, toml_path)
    if raw is None:
        return default
    problem = f"{'/'.join(toml_path)} (or {env_var}) must be a whole number >= 1, not {raw!r}."
    if isinstance(raw, bool) or not isinstance(raw, (int, str)):
        raise ValueError(problem)
    try:
        value = int(str(raw).strip())
    except ValueError:
        raise ValueError(problem) from None
    if value < 1:
        raise ValueError(problem)
    return value


# Off by an explicit word, not 0, as `_get_optional_float`: `= 0` would
# read as "score zero premises". Absent means None too. A wrapper so the
# bool/float/parse rules of `_get_positive_int` are not copied.
def _get_optional_positive_int(env_var: str, *toml_path: str) -> "int | None":
    """A whole number of at least 1, or None for "no cap"."""
    raw = _raw_setting(env_var, toml_path)
    if isinstance(raw, str) and raw.strip().lower() in ("", "off", "none", "false"):
        return None
    # `default=0` can only come back from absence: every written value
    # below 1 is rejected.
    return _get_positive_int(env_var, *toml_path, default=0) or None


def _get_optional_float(
    env_var: str, *toml_path: str, default: "float | None" = None
) -> "float | None":
    """A positive duration in seconds, or None for "no limit".

    Off is an explicit word ("", "off", "none", "false"); 0 would read as
    "zero seconds" and is rejected. `default` applies only when absent, so
    a setting with a non-None default can still be switched off.
    """
    raw = _raw_setting(env_var, toml_path)
    if raw is None:
        return default
    # Both sources: config.toml.example itself writes `= "off"`.
    if isinstance(raw, str):
        raw = raw.strip()
        if raw.lower() in ("", "off", "none", "false"):
            return None  # explicitly off, regardless of `default`
    # Built once, raised from three places, so the message cannot drift.
    complaint = ValueError(
        f"{'/'.join(toml_path)} (or {env_var}) must be a positive number of "
        f'seconds, or "off", not {raw!r}.'
    )
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        raise complaint
    try:
        seconds = float(raw)
    except ValueError:
        raise complaint from None
    if not math.isfinite(seconds) or seconds <= 0:
        raise complaint
    return seconds


def _raw_setting(env_var: str, toml_path: tuple[str, ...]) -> Any:
    """The unparsed value of one setting: the env var if set, else the
    TOML node at `toml_path`, else None."""
    if env_var in os.environ:
        return os.environ[env_var]
    node = _toml
    for key in toml_path:
        if not isinstance(node, dict):
            return None
        node = node.get(key)
    return node


def _get_bool(env_var: str, *toml_path: str, default: bool) -> bool:
    """A bool setting. Env strings "false"/"0"/"no" read as False, since
    bool("false") is True.

    A non-bool TOML node raises: `collapse_citations = "false"` silently
    meant the default."""
    raw = _raw_setting(env_var, toml_path)
    if raw is None:
        return default
    # The environment is held to the same bar (#968): `PARSER_OCR=ture`
    # raises rather than reading as False. Empty is False.
    if env_var in os.environ:
        word = raw.strip().lower()
        if word in ("1", "true", "yes", "on"):
            return True
        if word in ("", "0", "false", "no", "off"):
            return False
    elif isinstance(raw, bool):
        return raw
    raise ValueError(f"{'/'.join(toml_path)} (or {env_var}) must be true or false, not {raw!r}.")


def _get_workers(env_var: str, *toml_path: str, default: int) -> "int | str":
    """A positive int, or the literal "auto".

    Validated at load, since "0 workers" would surface far from its cause.
    `bool` is rejected: TOML `workers = true` would quietly mean 1.
    """
    raw = _raw_setting(env_var, toml_path)
    if raw is None:
        return default
    if isinstance(raw, str):
        if raw.strip().lower() == "auto":
            return "auto"
        raw = raw.strip()
    # Built once, as in `_get_optional_float`.
    complaint = ValueError(
        f'{"/".join(toml_path)} (or {env_var}) must be a positive integer or "auto", not {raw!r}.'
    )
    if isinstance(raw, bool) or not isinstance(raw, (int, str)):
        raise complaint
    try:
        workers = int(raw)
    except ValueError:
        raise complaint from None
    if workers < 1:
        raise complaint
    return workers


def _get_choice(env_var: str, *toml_path: str, default: str, choices: tuple[str, ...]) -> str:
    """One of `choices`, matched ignoring case and surrounding space, and
    returned as `choices` spells it.

    A typo is reported here with the alternatives, not later from
    `multiprocessing.get_context()` or logging. The one loader for every
    enum setting (#847, #848).
    """
    raw = _get(env_var, *toml_path, default=default).strip()
    for choice in choices:
        if choice.lower() == raw.lower():
            return choice
    raise ValueError(
        f"{'/'.join(toml_path)} (or {env_var}) must be one of {', '.join(choices)}, not {raw!r}."
    )


_AUTHOR_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")
# Row names of the authorship report, the shapes of a run's id, and names
# Windows keeps: an id is a file name and shares its journal with run ids.
_NOT_AN_AUTHOR = re.compile(
    r"agents|declared|r[0-9a-f]{12}|snapshot-.*|con|prn|aux|nul|(com|lpt)[0-9]"
)


def is_author_id(name: object) -> bool:
    return (
        isinstance(name, str)
        and _AUTHOR_ID.fullmatch(name) is not None
        and _NOT_AN_AUTHOR.fullmatch(name) is None
    )


def _get_author_id(env_var: str, *toml_path: str, default: str) -> str:
    raw = _get(env_var, *toml_path, default=default)
    if is_author_id(raw):
        return raw
    raise ValueError(
        f"{'/'.join(toml_path)} (or {env_var}) must be lowercase letters, digits and "
        f"hyphens, at most 32, and not a reserved name; not {raw!r}."
    )
