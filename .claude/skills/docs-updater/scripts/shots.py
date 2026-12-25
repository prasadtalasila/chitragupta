#!/usr/bin/env python3
"""The documentation's pictures: what makes each one, and what a retake really changed.

shots.py list                 every picture, its maker and the pages that show it
shots.py compare [--restore]  the working tree's pictures against the last commit
"""

import argparse
import io
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
IMAGES = Path("docs/images")
TESTS = Path("frontend/e2e")
BY_HAND = {
    "docs/images/demo.gif": "the demo-recorder skill",
    "docs/images/figure-drawer/twin-loop.png": "by hand: references/pictures.md",
    "docs/images/reviewer-copy/redline-example.png": "by hand: references/pictures.md",
}
# The top bar shows the version, which widens and shifts everything on its row.
TOP_BAR = 48
CSS_WIDTHS = (1408, 1360, 1200, 704, 390)
VISIBLE = 40


def pictures(root: Path) -> list[str]:
    found = (path for path in (root / IMAGES).rglob("*") if path.is_file())
    return sorted(path.relative_to(root).as_posix() for path in found)


def maker_of(picture: str, tests: dict[str, str]) -> str | None:
    if picture in BY_HAND:
        return BY_HAND[picture]
    named = f'"{Path(picture).stem}"'
    return next((name for name, text in tests.items() if named in text), None)


def pages_showing(picture: str, pages: dict[str, str]) -> list[str]:
    tail = picture.removeprefix(IMAGES.as_posix())
    shown = re.compile(rf"images{re.escape(tail)}(?=[)\"\s])")
    return [name for name, text in pages.items() if shown.search(text)]


def _texts(root: Path, paths) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8") for p in sorted(paths)}


def problems_in(root: Path) -> tuple[list[str], list[str]]:
    tests = _texts(root, (root / TESTS).glob("docs-*.test.ts"))
    pages = _texts(root, [root / "README.md", *(root / "docs").rglob("*.md")])
    lines, problems = [], []
    for picture in pictures(root):
        maker, shown = maker_of(picture, tests), pages_showing(picture, pages)
        lines.append(f"{picture}  <- {maker or '?'}  -> {', '.join(shown) or '-'}")
        if maker is None:
            problems.append(f"{picture}: no docs-*.test.ts takes it, and BY_HAND does not list it")
        if not shown:
            problems.append(f"{picture}: no page shows it")
    return lines, problems


def css_scale(width: int) -> float:
    """Device pixels per CSS pixel, from the widths docs-*.test.ts sets; 0 for a cropped picture."""
    return next((width / css for css in CSS_WIDTHS if width / css in (1, 1.4, 1.5, 2)), 0)


def changed_share(before: bytes, after: bytes) -> float | None:
    """The share of pixels that differ below the top bar, in percent; None for another size."""
    from PIL import Image, ImageChops

    old, new = (Image.open(io.BytesIO(data)).convert("L") for data in (before, after))
    if old.size != new.size:
        return None
    width, height = new.size
    seen = ImageChops.difference(old, new).point(lambda value: 255 if value > VISIBLE else 0)
    body = seen.crop((0, round(TOP_BAR * css_scale(width)), width, height))
    return 100 * body.histogram()[255] / (width * height)


def _git(root: Path, *args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=root, check=True, capture_output=True).stdout


def compare(root: Path, restore: bool) -> list[str]:
    names = _git(root, "diff", "--name-only", "HEAD", "--", f"{IMAGES}/*.png").decode().split()
    lines, same = [], []
    for name in names:
        if not (root / name).is_file():
            lines.append(f"DELETED  {name}")
            continue
        share = changed_share(_git(root, "show", f"HEAD:{name}"), (root / name).read_bytes())
        if share == 0:
            same.append(name)
        else:
            lines.append(f"{'NEW SIZE' if share is None else f'{share:7.3f}%'}  {name}")
    if restore and same:
        _git(root, "checkout", "HEAD", "--", *same)
    done = "restored" if restore else "--restore puts them back"
    lines.append(f"{len(same)} picture(s) differ only in the top bar ({done})")
    return sorted(lines[:-1], reverse=True) + lines[-1:]


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    sub.add_parser("compare").add_argument("--restore", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "compare":
        print("\n".join(compare(root, args.restore)))
        return 0
    lines, problems = problems_in(root)
    print("\n".join(lines))
    for problem in problems:
        print(f"PROBLEM  {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
