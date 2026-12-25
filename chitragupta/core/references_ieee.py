"""One IEEE-style bibliography entry, from a ledger row's fields. Nothing here touches the
ledger.
"""

import re

from chitragupta.core.corpus import bib_names


def _initials(first: str) -> str:
    """`Jane Mary` -> `J. M.`, `J.-P.` -> `J.-P.`."""
    out = []
    for part in first.split():
        segments = (
            " ".join(f"{piece[0]}." for piece in segment.split(".") if piece)
            for segment in part.split("-")
        )
        out.append("-".join(segment for segment in segments if segment))
    return " ".join(part for part in out if part)


def _format_name(name: str) -> str:
    """IEEE order: "Doe, Jane" -> "J. Doe"."""
    name = name.strip()
    # Braced corporate authors are one unit. Kept here: in the shared helper it would change what
    # the ledger records.
    if name.startswith("{") and name.endswith("}"):
        return name[1:-1].strip()
    first, last = bib_names.split_name(name)
    initials = _initials(first)
    return f"{initials} {last}".strip()


def _format_authors(field: str) -> str:
    """Past six names, "et al.". BibTeX's "and others" is never an author named "others"."""
    names, truncated = bib_names.split_authors(field)
    if not names:
        return ""
    formatted = [_format_name(n) for n in names]
    if truncated or len(formatted) > 6:
        return f"{formatted[0]} et al."
    if len(formatted) == 1:
        return formatted[0]
    if len(formatted) == 2:
        return f"{formatted[0]} and {formatted[1]}"
    return ", ".join(formatted[:-1]) + f", and {formatted[-1]}"


# In preference order: an @inbook can carry both, and there "booktitle" is right.
_VENUE_FIELDS = ("booktitle", "journaltitle", "journal")


def _md_escape(text: str) -> str:
    """So a title's underscores cannot italicize the reference list."""
    return re.sub(r"([*_`\[\]])", r"\\\1", text)


def format_entry(citekey: str, title: str, year: str, fields: dict[str, str]) -> str:
    """`fields` may be empty; the entry then degrades to title and year."""
    fields = {k.lower(): v for k, v in fields.items()}
    parts = [
        _authors_part(fields),
        _title_part(title, fields),
        _venue_part(fields),
        *_locator_parts(fields),
        _publisher_part(fields),
    ]
    if year:
        parts.append(_md_escape(str(year).strip()))

    entry = _join(parts)
    if not entry:
        return f"{citekey}."
    return entry if entry.endswith(".") else f"{entry}."


def _authors_part(fields: dict[str, str]) -> str:
    authors = _format_authors(fields.get("author", ""))
    if not authors and fields.get("editor"):
        authors = f"{_format_authors(fields['editor'])}, Eds."
    return _md_escape(authors) if authors else ""


def _strip_trailing_period(title: str) -> str:
    """Not an abbreviation's ("U.S.")."""
    if not title.endswith(".") or re.search(r"(?:^|\.)[A-Za-z]\.$", title):
        return title
    return title[:-1]


def _title_part(title: str, fields: dict[str, str]) -> str:
    """Quoted when the work sits inside a container, italicised when it is the publication. Decided
    by a container field, not the entry type: exports use @misc for preprints and books alike.
    """
    title = _md_escape(_strip_trailing_period((title or "").strip()))
    if not title:
        return ""
    has_container = any(fields.get(f) for f in _VENUE_FIELDS)
    return f'"{title},"' if has_container else f"*{title}*"


def _venue_part(fields: dict[str, str]) -> str:
    field_name = next((f for f in _VENUE_FIELDS if fields.get(f)), "")
    if not field_name:
        return ""
    venue = _md_escape(fields[field_name].strip())
    prefix = "in " if field_name == "booktitle" else ""
    return f"{prefix}*{venue}*"


def _locator_parts(fields: dict[str, str]) -> list[str]:
    parts = []
    if fields.get("volume"):
        parts.append(f"vol. {_md_escape(fields['volume'])}")
    if fields.get("number"):
        parts.append(f"no. {_md_escape(fields['number'])}")
    if fields.get("pages"):
        # IEEE prints an en dash for "1--10" and "1-10" alike. A single hyphen not after a digit
        # stays: "A-12" is one page.
        pages = re.sub(r"(?<=\S)--+(?=\S)|(?<=\d)-(?=[A-Za-z]*\d)", "–", fields["pages"].strip())
        label = "pp." if re.search(r"[–,]", pages) else "p."
        parts.append(f"{label} {_md_escape(pages)}")
    return parts


def _publisher_part(fields: dict[str, str]) -> str:
    """Only the most specific one."""
    for field_name in ("school", "institution", "publisher", "organization"):
        if fields.get(field_name):
            return _md_escape(fields[field_name].strip())
    return ""


def _join(parts: list[str]) -> str:
    """A quoted title carries its comma inside (`"Title,"`), so a space follows."""
    out = ""
    for part in (p for p in parts if p):
        if not out:
            out = part
        elif out.endswith(',"'):
            out += f" {part}"
        else:
            out += f", {part}"
    return out
