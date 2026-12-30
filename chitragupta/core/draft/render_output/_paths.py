"""Where a rendered draft lands, and which inputs count as Markdown."""

from pathlib import Path

from chitragupta.core import config
from chitragupta.core.draft.render_output._errors import OutsideContentDir


# Anything else is a real conversion and goes to pandoc.
MARKDOWN_SUFFIXES = {".md", ".markdown"}


def output_dir_for(input_path: Path) -> Path:
    """The draft's place under `DRAFTS_DIR` mirrored into `RENDERED_DIR`, or flat `RENDERED_DIR` for
    a draft elsewhere under `content/`.
    Every path this returns resolves inside `config.CONTENT_DIR`. A directory resolving outside
    (config or symlinks) raises `OutsideContentDir` rather than redirecting. A non-draft caller
    passes `render(output_dir=...)` instead of adding a second mirror root here.
    """
    for label, directory in (("rendered", config.RENDERED_DIR), ("drafts", config.DRAFTS_DIR)):
        if not config.resolves_inside(directory, config.CONTENT_DIR):
            raise OutsideContentDir(
                f"{directory} resolves to {directory.resolve()}, outside the content "
                f"directory {config.CONTENT_DIR.resolve()}. Rendering mirrors a draft's "
                f"path from content/drafts/ into content/rendered/, so a '{label}' that "
                "points out of the content directory has no mirror to compute and would "
                "write where nothing else in this pipeline looks. Move it back, or point "
                "[content].dir (config.toml) at wherever it really lives."
            )

    mirrored = config.mirrored_dir(input_path, config.DRAFTS_DIR, config.RENDERED_DIR)
    if mirrored is None:
        return config.RENDERED_DIR

    if not config.resolves_inside(mirrored, config.RENDERED_DIR):
        raise OutsideContentDir(
            f"{mirrored} resolves to {mirrored.resolve()}, outside "
            f"{config.RENDERED_DIR.resolve()}. A draft's own path is never a reason to "
            "write outside the content directory -- remove the symlink, or render the "
            "draft from a topic directory that isn't one."
        )
    return mirrored


def target_dir(input_path: Path, output_dir: str | Path | None) -> Path:
    """The caller's own is confined to `content/` exactly like the default."""
    if output_dir is None:
        return output_dir_for(input_path)
    out_dir = Path(output_dir)
    if not config.resolves_inside(out_dir, config.CONTENT_DIR):
        raise OutsideContentDir(
            f"{out_dir} resolves to {out_dir.resolve()}, outside the content "
            f"directory {config.CONTENT_DIR.resolve()}. Naming an output "
            "directory does not widen where this pipeline may write -- see "
            "config.require_inside_content, and point [content].dir "
            "(config.toml) at the tree you are really working in."
        )
    return out_dir
