from chitragupta.core import config
from chitragupta.core.draft import dossier

DISMISSED = "| id | rule | match | sentence | reason | date | by |\n"
FIXED = "| id | rule | match | replacement | sentence | date | by |\n"


def draft_file(draft):
    return config.DRAFTS_DIR / f"{draft}.md"


def chose(
    draft, rule, match, times, replacement=None, by="person", date="2026-12-01", reason="meant"
):
    folder = config.DOSSIERS_DIR / draft
    folder.mkdir(parents=True, exist_ok=True)
    draft_file(draft).parent.mkdir(parents=True, exist_ok=True)
    draft_file(draft).touch()
    (folder / dossier.SCOPE_MD).write_text("# Scope\n", encoding="utf-8")
    name = dossier.STYLE_DISMISSED_MD if replacement is None else dossier.STYLE_FIXED_MD
    table = folder / name
    old = table.read_text(encoding="utf-8") if table.is_file() else ""
    start = old.count("\n")
    with table.open("a", encoding="utf-8") as out:
        if not old:
            out.write(DISMISSED if replacement is None else FIXED)
        for number in range(start, start + times):
            sentence = f"sentence {number}."
            middle = (sentence, reason) if replacement is None else (replacement, sentence)
            out.write(f"| i{number} | {rule} | {match} | {' | '.join(middle)} | {date} | {by} |\n")


def dismissed_often():
    for draft in ("one", "two"):
        chose(draft, "proselint.Very", "very", 3)
