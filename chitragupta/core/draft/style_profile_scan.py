"""Where a draft's headings are, line by line, for `style_profile` (#1181).

A heading is what a repair edits unattended, so a commented `\\section`,
a `#` with no space and anything in a code fence are never one.
"""

import re

_TEX_HEADING = re.compile(r"\\(?:sub){0,2}section\*?\s*(?:\[[^\]]*\])?\s*\{")
_TEX_COMMAND = re.compile(r"\\[A-Za-z]+\*?\s*")
_MD_HEADING = re.compile(r"#{1,6} +(.*)")
_FENCE = re.compile(r"\s{0,3}(```|~~~)")


def tex_title(line: str) -> str | None:
    """The title of a `\\section`-family line, braces balanced, with the
    text of any inner command kept; None for a comment or no heading."""
    stripped = line.lstrip()
    match = None if stripped.startswith("%") else _TEX_HEADING.match(stripped)
    if match is None:
        return None
    depth, start = 1, match.end()
    for position in range(start, len(stripped)):
        depth += {"{": 1, "}": -1}.get(stripped[position], 0)
        if depth == 0:
            title = _TEX_COMMAND.sub("", stripped[start:position])
            return " ".join(title.replace("{", "").replace("}", "").split())
    return None


def markdown_entries(lines: list[str]) -> list[tuple[str | None, str]]:
    entries: list[tuple[str | None, str]] = []
    fence = None
    for line in lines:
        marker = _FENCE.match(line)
        if fence is None and marker:
            fence = marker.group(1)
            entries.append((None, ""))
        elif fence is not None:
            if marker and marker.group(1) == fence:
                fence = None
            entries.append((None, ""))
        elif heading := _MD_HEADING.fullmatch(line):
            entries.append((heading.group(1).strip(), ""))
        else:
            entries.append((None, line))
    return entries
