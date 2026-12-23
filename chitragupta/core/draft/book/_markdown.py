"""`book.md`: the outline as Markdown, hyperlinking the chapter files beside it."""

from chitragupta.core.draft.book._plan import Entry, Plan

PAGE_FILES = {"glossary": "glossary.tex", "symbols": "notation.tex", "solutions": "solutions.tex"}


def _entry(entry: Entry, pages: set[str]) -> list[str]:
    if entry.generated:
        name = PAGE_FILES.get(entry.id)
        if entry.id in pages and name:
            return [f"- [{entry.title}]({name})"]
        return []
    if not entry.sections or entry.unit != entry.id:
        return [f"- [{entry.title}]({entry.unit}.tex)"]
    return [
        f"### {entry.title}",
        "",
        *(f"- [{title}]({entry.unit}.tex#{section})" for section, title in entry.sections),
        "",
    ]


def book_markdown(plan: Plan, author: str, pages: set[str]) -> str:
    lines = [f"# {plan.title}", "", author, ""]
    for part in plan.parts:
        lines += [f"## {part.title}", ""]
        for entry in part.entries:
            lines += _entry(entry, pages)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
