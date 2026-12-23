"""Local files a draft references, copied beside the rendered output. A draft's references are never
grounds to read or write outside its directory.
"""

import re
import shutil
from pathlib import Path
from urllib.parse import unquote

from chitragupta.core import config
from chitragupta.core.draft.render_output._citeproc import aliased_bib_text
from chitragupta.core.draft.render_output._figures import (
    _figure_refs,
    _local_tex_include_refs,
    _resolve_sibling,
)


# Includes CommonMark's `![alt](<my figure.png>)`. The alt text admits one level of nested brackets
# for a caption's `[@key]` cite.
_MD_IMAGE_RE = re.compile(
    r"!\[(?:[^\[\]]|\[[^\[\]]*\])*\]"
    r'\((?:<(?P<angled>[^>]*)>|(?P<bare>[^)\s]+))(?:\s+"[^"]*")?\)'
)
# pandoc fetches these itself; nothing local to copy.
_URI_SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def _local_image_refs(text: str) -> list[str]:
    """Percent-decoded, since a bare destination spells a space as `%20`."""
    return [
        unquote(ref)
        for ref in (m.group("angled") or m.group("bare") for m in _MD_IMAGE_RE.finditer(text))
        if not _URI_SCHEME_RE.match(ref)
    ]


def _copy_local_images(input_path: Path, dest_dir: Path) -> None:
    """An unresolvable reference is skipped for pandoc to report; one `_resolve_sibling` refuses
    (absolute, `..`, or a symlink out of the directory) is skipped too.
    """
    for ref in _local_image_refs(input_path.read_text(encoding="utf-8")):
        src = _resolve_sibling(input_path.parent, ref)
        if src is None:
            continue
        _copy_beside(src, dest_dir / ref)


def _escapes(draft_dir: Path, ref: str) -> bool:
    """pandoc and TeX open the spelled name, and the TeX read fence judges the name, not where a
    symlink leads. Absolute and `..` spellings answer False: the fence refuses those itself.
    """
    ref_path = Path(ref)
    if ref_path.is_absolute() or ".." in ref_path.parts:
        return False
    candidate = draft_dir / ref_path
    return candidate.is_file() and not config.resolves_inside(candidate, draft_dir)


def _refuse_escaping_refs(input_path: Path, text: str) -> None:
    """Raises `OutsideContentDir` for a symlink out of the draft's directory, before pandoc or the
    TeX engine runs. Skipping is not enough: both open the spelled name, so the target would be
    compiled in anyway. An included file is checked with and without `.tex`.
    """
    refs = [(ref, (ref, f"{ref}.tex")) for ref in _local_tex_include_refs(text)]
    refs += [(ref, (ref,)) for ref in _local_image_refs(text)]
    for ref, spellings in refs:
        if any(_escapes(input_path.parent, spelling) for spelling in spellings):
            raise config.OutsideContentDir(
                f"{input_path} references {ref}, which resolves outside "
                f"{input_path.parent} through a symlink. pandoc and the TeX engine "
                "would read it wherever it points; copy the file into the "
                "draft's directory instead."
            )


def _copy_beside(src: Path, dst: Path) -> None:
    """`--output-dir` may name the draft's own directory, where `shutil.copy2` raises
    `SameFileError`.
    """
    if src.resolve() == dst.resolve():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def _copy_local_tex_includes(input_path: Path, dest_dir: Path) -> None:
    """With `_copy_local_images`' skip rules."""
    for ref in _figure_refs(input_path.read_text(encoding="utf-8")):
        src = _resolve_sibling(input_path.parent, ref)
        if src is None:
            continue
        _copy_beside(src, dest_dir / ref)


def _copy_book_bibliography(dest_dir: Path) -> None:
    """A fragment defers citations to the book's own bibliography. `config.BIB_FILE_PATH` is the
    user's own export and is never modified; this writes a copy whose keys are aliased as the
    fragments' are.
    """
    if not config.BIB_FILE_PATH.is_file():
        return
    text = config.BIB_FILE_PATH.read_text(encoding="utf-8")
    dest_dir.mkdir(parents=True, exist_ok=True)
    (dest_dir / config.BIB_FILE_PATH.name).write_text(aliased_bib_text(text), encoding="utf-8")
