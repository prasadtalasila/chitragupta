"""What this interpreter can use of what the settings offer. Looks modules up and imports none."""

import importlib.util

from chitragupta.core.settings.spec import Setting

# Every module the `enrich` extra installs, not one of them: a partial install is the likely fault.
ENRICH_MODULES = (
    "torch",
    "torchvision",
    "sentence_transformers",
    "chromadb",
    "bertopic",
    "docling",
    "adapters",
    "scipy",
    "networkx",
    "pypdfium2",
)
DOCLING_ONLY = ("parser.ocr", "parser.formulas", "parser.start_method")
ENRICH_TABLES = ("enrich", "discover")
INSTALL = "chitragupta install enrich"


def missing() -> frozenset[str]:
    """ "docling" and "enrich", each when it cannot be imported."""
    absent = {m for m in ENRICH_MODULES if importlib.util.find_spec(m) is None}
    found = {"enrich"} if absent else set()
    return frozenset(found | ({"docling"} if "docling" in absent else set()))


def needs(setting: Setting) -> str | None:
    if setting.table in ENRICH_TABLES:
        return "enrich"
    return "docling" if setting.name in DOCLING_ONLY else None


def choices(setting: Setting, absent: frozenset[str]) -> tuple[str, ...]:
    if setting.name == "parser.backend" and "docling" in absent:
        return tuple(c for c in setting.choices if c != "docling")
    return setting.choices


def unusable(setting: Setting, value: object, absent: frozenset[str]) -> str | None:
    """Why `value` cannot be chosen here."""
    need = needs(setting)
    if value == "docling" and setting.name == "parser.backend":
        need = "docling"
    if need not in absent:
        return None
    what = "docling" if need == "docling" else "the enrich extra"
    return f"{setting.name} needs {what}, which is not installed: {INSTALL}"
