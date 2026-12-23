r"""Which directory answers a question about an assembled book: fragments resolve beside the
assembly, where LaTeX resolves `\input`; records are reached from the drafts directory, since
`spec.spec_dir` requires a path under `config.DRAFTS_DIR`.
"""

from pathlib import Path

from chitragupta.core import config


def drafts_dir_for(assembled: Path) -> Path:
    """Falls back to `assembled.parent` outside `content/rendered/`: an older book still has its
    units beside it.
    """
    mirrored = config.mirrored_dir(assembled, config.RENDERED_DIR, config.DRAFTS_DIR)
    return Path(assembled).parent if mirrored is None else mirrored


def review_dir_for(draft: Path) -> "Path | None":
    """`content/rendered/` is tried after `content/drafts/` so every book's `book.union.md` does not
    collide in one flat file.
    """
    for source in (config.DRAFTS_DIR, config.RENDERED_DIR):
        mirrored = config.mirrored_dir(draft, source, config.REVIEW_DIR)
        if mirrored is not None:
            return mirrored
    return None
