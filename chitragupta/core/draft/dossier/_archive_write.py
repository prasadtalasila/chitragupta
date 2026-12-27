"""Writing a backup file: whole, under a hidden name until it is."""

import contextlib
import errno
import tarfile
from collections.abc import Iterator, Mapping
from pathlib import Path

from chitragupta.core.draft.dossier._archive_name import upload_holder


@contextlib.contextmanager
def held_for(path: Path) -> Iterator[Path]:
    """The hidden file beside `path` to write first. The caller moves it once it is whole; what
    stops it earlier, an interrupt too, leaves no file.
    """
    held = upload_holder(path.parent)
    try:
        yield held
    except OSError as error:
        full = error.errno == errno.ENOSPC and error.filename is None
        if full or error.filename in (held, str(held)):
            error.filename = str(path)
        raise
    finally:
        held.unlink(missing_ok=True)


@contextlib.contextmanager
def packed(
    out: Path, members: list[tuple[Path, str]], header: Mapping[str, str]
) -> Iterator[tarfile.TarFile]:
    # `dereference`: a file with a second hard link would else become a link, which `restore`
    # refuses.
    with tarfile.open(
        out, "w:gz", format=tarfile.PAX_FORMAT, pax_headers=header, dereference=True
    ) as archive:
        for path, name in members:
            archive.add(path, arcname=name)
        yield archive
