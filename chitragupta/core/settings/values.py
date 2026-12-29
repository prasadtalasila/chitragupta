"""One typed value read as `core/config_load.py` would read it, and written back as typed."""

import math

from chitragupta.core import config_author
from chitragupta.core.refusals import Refusal
from chitragupta.core.settings.spec import Setting

_OFF = ("", "off", "none", "false")
# The TOML types `core/config_load.py` takes for each kind; `bool` is never a number.
_TAKES = {
    "bool": (bool,),
    "int": (int, str),
    "float": (int, float),
    "workers": (int, str),
    "seconds_or_off": (int, float, str),
    "int_or_off": (int, str),
}


class Wrong(str):
    """What the file holds where the loader would refuse it: named, a table's contents never."""


def _shown(raw: object) -> Wrong:
    if isinstance(raw, dict):
        return Wrong("a table")
    return Wrong("an array" if isinstance(raw, list) else repr(raw))


def from_file(setting: Setting, raw: object) -> object:
    takes = _TAKES.get(setting.kind, (str,))
    whole = isinstance(raw, float) and raw.is_integer()
    # As the loader: its plain integer getter takes 200.0, its positive one does not.
    if setting.kind == "int" and whole and not setting.minimum:
        raw = int(raw)
    if not isinstance(raw, takes) or (isinstance(raw, bool) and bool not in takes):
        return _shown(raw)
    try:
        return parse(setting, to_text(raw))
    except Refusal:
        return _shown(raw)


def to_text(value: object) -> str:
    if value is None:
        return "off"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _refuse(setting: Setting, wanted: str) -> Refusal:
    return Refusal(f"{setting.name} must be {wanted}")


def _text(setting: Setting, text: str) -> str:
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        raise _refuse(setting, "UTF-8 text") from None
    if "\0" in text:
        raise _refuse(setting, "without a NUL character")
    # An empty default means "use the shipped one".
    if setting.default and not text.strip():
        raise _refuse(setting, "given")
    return text


def _author(setting: Setting, text: str) -> str:
    if not config_author.is_author_id(text):
        raise _refuse(setting, "1 to 32 lowercase letters, digits and hyphens, and not reserved")
    return text


def _bool(setting: Setting, text: str) -> bool:
    word = text.strip().lower()
    if word not in ("true", "false"):
        raise _refuse(setting, "true or false")
    return word == "true"


def _choice(setting: Setting, text: str) -> str:
    for choice in setting.choices:
        if choice.lower() == text.strip().lower():
            return choice
    raise _refuse(setting, f"one of {', '.join(setting.choices)}")


def _bounds(setting: Setting) -> str:
    if setting.minimum is None:
        return ""
    if setting.maximum is None:
        return f" at least {setting.minimum:g}"
    return f" between {setting.minimum:g} and {setting.maximum:g}"


def _within(setting: Setting, number: float) -> bool:
    low = setting.minimum is None or number >= setting.minimum
    return low and (setting.maximum is None or number <= setting.maximum)


def _int(setting: Setting, text: str) -> int:
    try:
        number = int(text.strip())
    except ValueError:
        number = None
    if number is None or not _within(setting, number):
        raise _refuse(setting, f"a whole number{_bounds(setting)}")
    return number


def _float(setting: Setting, text: str) -> float:
    try:
        number = float(text.strip())
    except ValueError:
        number = math.nan
    # A bounded setting is also refused when infinite, as its loader does.
    bad = math.isnan(number) or (setting.minimum is not None and math.isinf(number))
    if bad or not _within(setting, number):
        raise _refuse(setting, f"a number{_bounds(setting)}")
    return number


def _workers(setting: Setting, text: str) -> "int | str":
    if text.strip().lower() == "auto":
        return "auto"
    try:
        number = int(text.strip())
    except ValueError:
        number = 0
    if number < 1:
        raise _refuse(setting, 'a positive whole number or "auto"')
    return number


def _seconds(setting: Setting, text: str) -> "float | None":
    if text.strip().lower() in _OFF:
        return None
    try:
        number = float(text.strip())
    except ValueError:
        number = 0.0
    if not math.isfinite(number) or number <= 0:
        raise _refuse(setting, 'a positive number of seconds, or "off"')
    return number


def _int_or_off(setting: Setting, text: str) -> "int | None":
    return None if text.strip().lower() in _OFF else _int(setting, text)


_PARSERS = {
    "text": _text,
    "path": _text,
    "content_dir": _text,
    "model": _text,
    "author_id": _author,
    "bool": _bool,
    "choice": _choice,
    "int": _int,
    "float": _float,
    "workers": _workers,
    "seconds_or_off": _seconds,
    "int_or_off": _int_or_off,
}


def parse(setting: Setting, text: str) -> object:
    return _PARSERS[setting.kind](setting, text)
