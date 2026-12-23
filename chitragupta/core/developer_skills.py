"""Which skills are this repository's own developer tooling, marked by `metadata: audience:
developer` in `SKILL.md`.

Offered in a checkout, never distributed. Stdlib-only and import-free: `scripts/release.py` loads
this file by path.
"""

import re
from pathlib import Path

SKILL_TREES = (".claude/skills", ".agents/skills", ".opencode/skills")

# `\r?` for CRLF.
_MARKER = re.compile(
    r"^metadata:[ \t]*\r?\n(?:[ \t]+.*\n)*?[ \t]+audience:[ \t]*developer[ \t]*\r?$",
    re.MULTILINE,
)


def developer_skills(root: Path) -> set[str]:
    """POSIX paths relative to `root`. Only the frontmatter counts, not a body that describes the
    marker.
    """
    found = set()
    for tree in SKILL_TREES:
        for skill_md in (root / tree).glob("*/SKILL.md"):
            parts = skill_md.read_text(encoding="utf-8").split("---", 2)
            if len(parts) == 3 and _MARKER.search(parts[1]):
                found.add(skill_md.parent.relative_to(root).as_posix())
    return found


def is_developer_only(path: str, skills: set[str]) -> bool:
    return any(path == skill or path.startswith(skill + "/") for skill in skills)
