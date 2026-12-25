"""How a setting is read: the TOML load and the typed getters.

Imports nothing from `chitragupta`, so it cannot join an import cycle. The getters read `_toml` from
this module's globals, which tests patch.
"""

import math
import os
import tomllib
from pathlib import Path
from typing import Any

_toml: dict = {}


def help_requested(argv: list[str]) -> bool:
    """Whether `argv` asks for `-h`/`--help` before any `--`. `gate` reads only its first argument
    as help, so a later `--help` is a file name there: with no config.toml that gate must fail
    closed, never print OK on default settings.
    """
    flags = argv[1:]
    if "--" in flags:
        flags = flags[: flags.index("--")]
    verb = flags[1:] if flags[:1] == ["draft"] else flags
    if verb[:1] == ["gate"]:
        return [arg for arg in verb[1:] if arg != "--json"][:1] in (["-h"], ["--help"])
    return "-h" in flags or "--help" in flags


def is_checkout() -> bool:
    """An installed wheel never ships `pyproject.toml`."""
    return (Path(__file__).resolve().parents[2] / "pyproject.toml").is_file()


class NoProjectError(FileNotFoundError):
    """`fix` is the clause the advice ends with, so a caller can name it on its own line."""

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


class ConfigValueError(ValueError):
    """A setting's value refused: the CLI prints the message alone, so it names the key and its own
    value and never another one."""


def _shown(raw: Any) -> str:
    """A table or array is named, never printed: it may hold other settings."""
    if isinstance(raw, dict):
        return "a table"
    return "an array" if isinstance(raw, list) else repr(raw)


def _where(config_path: Path) -> str:
    if os.environ.get("CONFIG_PATH"):
        return f"CONFIG_PATH names {config_path}, which does not exist"
    if os.environ.get("CHITRAGUPTA_PROJECT"):
        return f"CHITRAGUPTA_PROJECT names {config_path.parent}, which holds no config.toml"
    return f"no config.toml found from {Path.cwd()} upward"


def load(config_path: Path, *, missing_ok: bool = False) -> None:
    """A hard failure, not a fallback to config.toml.example: running settings its owner never chose
    is worse than refusing to start. `missing_ok` is for `--help` alone.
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
    except tomllib.TOMLDecodeError as exc:
        raise ConfigValueError(f"{config_path} is not valid TOML: {exc}") from None
    except UnicodeDecodeError:
        raise ConfigValueError(f"{config_path} is not UTF-8 text") from None


def _get(env_var: str, *toml_path: str, default: str = "") -> str:
    """Raises on a non-string TOML node instead of falling back to `default`."""
    raw = _raw_setting(env_var, toml_path)
    if raw is None:
        return default
    if not isinstance(raw, str):
        raise ConfigValueError(
            f"{'/'.join(toml_path)} (or {env_var}) must be a string, not {_shown(raw)}."
        )
    return raw


def _get_float(env_var: str, *toml_path: str, default: float) -> float:
    raw = _raw_setting(env_var, toml_path)
    if raw is None:
        return default
    problem = f"{'/'.join(toml_path)} (or {env_var}) must be a number, not {_shown(raw)}."
    from_env = env_var in os.environ
    if from_env:
        try:
            value = float(raw)
        except ValueError:
            raise ConfigValueError(problem) from None
    elif isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ConfigValueError(problem)
    else:
        value = float(raw)
    if math.isnan(value):
        raise ConfigValueError(_nan_problem(env_var, toml_path, from_env))
    return value


def _nan_problem(env_var: str, toml_path: tuple[str, ...], from_env: bool) -> str:
    """`nan` compares false with every score, so it would silently invert a threshold."""
    key = f"[{'.'.join(toml_path[:-1])}].{toml_path[-1]}"
    where = f"{env_var} in the environment sets {key}" if from_env else f"{key} in config.toml"
    return f"{where} to nan, which is not a number; give a number or remove it for the default."


def _get_int(env_var: str, *toml_path: str, default: int) -> int:
    """Rejects a fractional value instead of truncating it. A string goes through `int()`, not
    `float()`, so a large integer never loses precision.
    """
    raw = _raw_setting(env_var, toml_path)
    if raw is None:
        return default
    problem = f"{'/'.join(toml_path)} (or {env_var}) must be a whole number, not {_shown(raw)}."
    if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
        raise ConfigValueError(problem)
    if isinstance(raw, str):
        try:
            return int(raw.strip())
        except ValueError:
            raise ConfigValueError(problem) from None
    if isinstance(raw, float):
        if not raw.is_integer():
            raise ConfigValueError(problem)
        return int(raw)
    return raw


def _get_positive_int(env_var: str, *toml_path: str, default: int) -> int:
    """A 0 here would fail later as a quietly empty result. `bool` is rejected because TOML `true`
    is an int subclass and would mean 1.
    """
    raw = _raw_setting(env_var, toml_path)
    if raw is None:
        return default
    problem = (
        f"{'/'.join(toml_path)} (or {env_var}) must be a whole number >= 1, not {_shown(raw)}."
    )
    if isinstance(raw, bool) or not isinstance(raw, (int, str)):
        raise ConfigValueError(problem)
    try:
        value = int(str(raw).strip())
    except ValueError:
        raise ConfigValueError(problem) from None
    if value < 1:
        raise ConfigValueError(problem)
    return value


# Off is an explicit word, not 0, which would read as "score zero premises". Absent means None.
def _get_optional_positive_int(env_var: str, *toml_path: str) -> "int | None":
    raw = _raw_setting(env_var, toml_path)
    if isinstance(raw, str) and raw.strip().lower() in ("", "off", "none", "false"):
        return None
    # `default=0` can only come back from absence: a written value below 1 is rejected.
    return _get_positive_int(env_var, *toml_path, default=0) or None


def _get_optional_float(
    env_var: str, *toml_path: str, default: "float | None" = None
) -> "float | None":
    """A positive duration in seconds, or None for "no limit". Off is an explicit word; 0 is
    rejected. `default` applies only when absent, so a non-None default can still be switched off.
    """
    raw = _raw_setting(env_var, toml_path)
    if raw is None:
        return default
    if isinstance(raw, str):
        raw = raw.strip()
        if raw.lower() in ("", "off", "none", "false"):
            return None  # explicitly off, regardless of `default`
    complaint = ConfigValueError(
        f"{'/'.join(toml_path)} (or {env_var}) must be a positive number of "
        f'seconds, or "off", not {_shown(raw)}.'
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
    if env_var in os.environ:
        return os.environ[env_var]
    node = _toml
    for key in toml_path:
        if not isinstance(node, dict):
            return None
        node = node.get(key)
    return node


def _get_bool(env_var: str, *toml_path: str, default: bool) -> bool:
    """A non-bool TOML node raises, and so does an environment typo: neither may silently mean the
    default.
    """
    raw = _raw_setting(env_var, toml_path)
    if raw is None:
        return default
    if env_var in os.environ:
        word = raw.strip().lower()
        if word in ("1", "true", "yes", "on"):
            return True
        if word in ("", "0", "false", "no", "off"):
            return False
    elif isinstance(raw, bool):
        return raw
    raise ConfigValueError(
        f"{'/'.join(toml_path)} (or {env_var}) must be true or false, not {_shown(raw)}."
    )


def _get_workers(env_var: str, *toml_path: str, default: int) -> "int | str":
    """Validated at load. `bool` is rejected: TOML `workers = true` would quietly mean 1."""
    raw = _raw_setting(env_var, toml_path)
    if raw is None:
        return default
    if isinstance(raw, str):
        if raw.strip().lower() == "auto":
            return "auto"
        raw = raw.strip()
    complaint = ConfigValueError(
        f'{"/".join(toml_path)} (or {env_var}) must be a positive integer or "auto", '
        f"not {_shown(raw)}."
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
    """Matched ignoring case and surrounding space, and returned as `choices` spells it."""
    raw = _get(env_var, *toml_path, default=default).strip()
    for choice in choices:
        if choice.lower() == raw.lower():
            return choice
    raise ConfigValueError(
        f"{'/'.join(toml_path)} (or {env_var}) must be one of {', '.join(choices)}, not {raw!r}."
    )
