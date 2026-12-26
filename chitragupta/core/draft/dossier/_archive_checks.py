"""What `dossier restore` refuses to unpack."""

import contextlib
import tarfile
import zlib
from collections.abc import Iterator
from pathlib import Path, PurePosixPath

from chitragupta.core.draft.dossier import DossierError, _archive_tokens
from chitragupta.core.refusals import NotFound

# A whitelist, so a hostile tarball cannot write elsewhere. Every root `bundle_members` emits must
# be here, or the whole archive is refused on restore.
ARCHIVE_ROOTS = ("drafts", "dossiers", "rendered", "review")

# What reading an archive that is cut off, damaged or hostile raises.
UNREADABLE = (
    OSError,
    EOFError,
    zlib.error,
    tarfile.TarError,
    ValueError,
    RecursionError,
    MemoryError,
)
_TOO_DEEP = "its headers are nested too deeply or need too much memory."
_CHUNK = 1 << 20


def why_unreadable(error: BaseException) -> str:
    if isinstance(error, (RecursionError, MemoryError)):
        return _TOO_DEEP
    # An OSError's own text names the full path.
    return getattr(error, "strerror", None) or str(error)


def safe_members(archive: tarfile.TarFile) -> Iterator[tarfile.TarInfo]:
    """Refuses the whole archive if any member is unsafe: a partially extracted backup looks like it
    worked. `extractall(filter="data")` repeats the traversal checks; this layer names *which*
    member was wrong and limits writes to our directories.
    """
    logs = 0
    for member in archive:
        if not (member.isfile() or member.isdir()):
            raise DossierError(
                f"{member.name!r} is not a regular file or directory "
                "(a link or device node). Refusing the whole archive."
            )
        name = PurePosixPath(member.name)
        if member.name == _archive_tokens.MEMBER and member.isfile():
            logs += 1
            if logs > 1:
                raise DossierError(
                    f"The archive holds {_archive_tokens.MEMBER} {logs} times. "
                    "Refusing the whole archive."
                )
            yield member
            continue
        if "\0" in member.name:
            raise DossierError(f"{member.name!r} is not a file name. Refusing the whole archive.")
        if name.is_absolute() or ".." in name.parts:
            raise DossierError(
                f"{member.name!r} escapes the extraction directory. Refusing the whole archive."
            )
        if not name.parts or name.parts[0] not in ARCHIVE_ROOTS:
            raise DossierError(
                f"{member.name!r} is not under {'/, '.join(ARCHIVE_ROOTS)}/. "
                "Refusing the whole archive."
            )
        yield member


def _read_whole(archive: tarfile.TarFile) -> list[tarfile.TarInfo]:
    members = list(safe_members(archive))
    # Names alone do not show damage after the last of them: gzip checks its sum at the end.
    while archive.fileobj.read(_CHUNK):
        pass
    return members


@contextlib.contextmanager
def checked_archive(path: Path) -> Iterator[tuple[tarfile.TarFile, list[tarfile.TarInfo]]]:
    """The archive and its members, once all of it has been read and found safe: only then may a
    caller write anything.
    """
    if not path.is_file():
        raise NotFound(f"No such archive: {path}")
    with contextlib.ExitStack() as stack:
        try:
            archive = stack.enter_context(tarfile.open(path, "r:gz"))
            members = _read_whole(archive)
        except UNREADABLE as error:
            if isinstance(error, OSError) and error.filename is not None:
                raise  # The archive may be whole: `failures` names the permission to change.
            raise DossierError(
                f"The archive cannot be read, so nothing was restored: {why_unreadable(error)}"
            ) from error
        yield archive, members
