"""Where the built webapp lives, and what to say when it is missing or stale. No web import: doctor
reads it too.
"""

from pathlib import Path

# Not `config.shipped`: doctor reports the build in a directory with no project.
SOURCE_ROOT = Path(__file__).resolve().parents[2]
APP_DIR = SOURCE_ROOT / "assets" / "webapp" / "app"
FRONTEND_DIR = SOURCE_ROOT / "frontend"
BUILD_COMMAND = "npm ci --ignore-scripts && npm run build"


def is_checkout() -> bool:
    return (FRONTEND_DIR / "package.json").is_file()


def missing_build_message(app_dir: Path) -> str | None:
    if (app_dir / "index.html").is_file():
        return None
    if is_checkout():
        return (
            f"the webapp is not built: {app_dir} has no index.html. "
            f"In {FRONTEND_DIR}, run '{BUILD_COMMAND}'"
        )
    return (
        f"this installed package has no built webapp: {app_dir} has no index.html. "
        "Reinstall it from PyPI with pip install --force-reinstall chitragupta-cli; "
        "a build from a git URL carries no built app"
    )


# Every npm script rewrites the generated API types, so their age says nothing about the build.
GENERATED = Path("api", "generated")


def stale_build(app_dir: Path, source_dir: Path) -> bool:
    built = (app_dir / "index.html").stat().st_mtime
    generated = source_dir / GENERATED
    return any(
        path.stat().st_mtime > built
        for path in source_dir.rglob("*")
        if path.is_file() and not path.is_relative_to(generated)
    )
