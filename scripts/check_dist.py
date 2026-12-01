#!/usr/bin/env python3
"""Hold the built wheel and sdist to what each should carry (#1303).

    python3 scripts/check_dist.py dist

Fails when the sdist carries `docs/`, when a relative link, `src`,
`href` or `srcset` in the wheel's docs (`docs/` and its top-level pages)
names a file the wheel does not hold, or when either file is over its
budget. The link half mirrors the check docs.yml runs on the published
site, so a file both reference cannot exist in only one of them.

The budgets are the files release.yml's steps built for #1303 (wheel
16,676,722 bytes, sdist 1,409,673) plus 10%. Raise one only when the
growth is wanted, in the PR that causes it.
"""

import posixpath
import re
import sys
import tarfile
import urllib.parse
import zipfile
from pathlib import Path

BUDGETS = {"wheel": 18_345_000, "sdist": 1_551_000}

_FENCE = re.compile(r"^(```|~~~).*?^\1", re.MULTILINE | re.DOTALL)
_CODE = re.compile(r"`[^`\n]*`")
_INLINE = re.compile(r"\]\(\s*(?:<([^>]+)>|([^)\s]+))")
_DEFINITION = re.compile(r"^\[[^\]]+\]:\s*(\S+)", re.MULTILINE)
_ATTRIBUTE = re.compile(r'(src|href|srcset)="([^"]*)"')
_EXTERNAL = re.compile(r"^([a-z][a-z0-9+.-]*:|#|//)", re.IGNORECASE)


def refs(text: str) -> "list[str]":
    """Every reference in one page, outside code."""
    text = _CODE.sub("", _FENCE.sub("", text))
    found = [a or b for a, b in _INLINE.findall(text)] + _DEFINITION.findall(text)
    for attr, value in _ATTRIBUTE.findall(text):
        if attr == "srcset":
            found += [c.split()[0] for c in value.split(",") if c.strip()]
        else:
            found.append(value)
    return found


def _scanned(name: str) -> bool:
    return name.endswith((".md", ".html")) and (name.startswith("docs/") or "/" not in name)


def broken_links(wheel: zipfile.ZipFile) -> "list[str]":
    names = set(wheel.namelist())
    held = set(names)
    for name in names:
        while name:
            name = posixpath.dirname(name)
            held.add(name)
    broken = []
    for page in sorted(filter(_scanned, names)):
        for ref in refs(wheel.read(page).decode("utf-8", "replace")):
            path = urllib.parse.unquote(ref.split("#")[0].split("?")[0])
            if _EXTERNAL.match(ref) or not path:
                continue
            target = posixpath.normpath(posixpath.join(posixpath.dirname(page), path))
            if path.startswith("/") or target not in held:
                broken.append(f"{page} links to {ref}, which the wheel does not hold")
    return broken


def _over_budget(kind: str, path: Path) -> "list[str]":
    size = path.stat().st_size
    if size <= BUDGETS[kind]:
        return []
    return [f"{kind} is {size:,} bytes, over its budget of {BUDGETS[kind]:,} ({path.name})"]


def problems(dist: Path) -> "list[str]":
    (wheel,) = dist.glob("*.whl")
    (sdist,) = dist.glob("*.tar.gz")
    with tarfile.open(sdist) as tf:
        docs = [n for n in tf.getnames() if n.partition("/")[2].startswith("docs/")]
    found = [f"sdist carries docs/ ({len(docs)} files), which only the wheel needs"] if docs else []
    with zipfile.ZipFile(wheel) as zf:
        found += broken_links(zf)
    return found + _over_budget("wheel", wheel) + _over_budget("sdist", sdist)


def main(argv: "list[str] | None" = None) -> int:
    (dist,) = sys.argv[1:] if argv is None else argv
    found = problems(Path(dist))
    for problem in found:
        print(f"::error::{problem}")
    if not found:
        print("check_dist: ok")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
