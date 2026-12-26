"""What `dossier restore` refuses to unpack, and how a backup of unknown origin is read."""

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
# In bytes. A small file can unpack to more than the disk or the memory holds, so `file_names` stops
# at each before it reads on.
UNPACKED_LIMIT = 2_147_483_648
_HEADERS_LIMIT = 134_217_728
_HEADER_LIMIT = 65_536
# In keys: every file's own header repeats the global one.
_GLOBAL_LIMIT = 100
_TOO_LARGE = "It unpacks to more than 2 GB, so the rest was not read."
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


class _Bounded:
    """`tarfile` seeks past what a file holds, so all it reads through here is headers."""

    def __init__(self, unpacked) -> None:
        self._unpacked = unpacked
        self._headers = 0
        self.tell = unpacked.tell
        self.close = unpacked.close

    def seek(self, to: int) -> None:
        if to > UNPACKED_LIMIT:
            raise DossierError(_TOO_LARGE)
        self._unpacked.seek(to)

    def read(self, size: int) -> bytes:
        self._headers += size
        if size > _HEADER_LIMIT or self._headers > _HEADERS_LIMIT:
            raise tarfile.ReadError(_TOO_DEEP)
        return self._unpacked.read(size)

    def to_end(self) -> None:
        """As far as gzip's own sum, which alone shows damage after the last file."""
        self.seek(UNPACKED_LIMIT)
        if self._unpacked.read(1):
            raise DossierError(_TOO_LARGE)


class _BoundedTar(tarfile.TarFile):
    @classmethod
    def taropen(cls, name, mode="r", fileobj=None, **kwargs) -> "_BoundedTar":
        return super().taropen(name, mode, _Bounded(fileobj), **kwargs)


def file_names(path: Path) -> tuple[list[str], dict[str, str]]:
    """The names of the files a backup holds, and its global header. Unpacks nothing to disk."""
    names, size = [], 0
    with _BoundedTar.open(path, mode="r:gz") as archive:
        for member in safe_members(archive):
            archive.members.clear()
            if len(archive.pax_headers) > _GLOBAL_LIMIT:
                raise tarfile.ReadError(_TOO_DEEP)
            # Beside what `seek` counts: a sparse file unpacks to more than it takes in the archive.
            size += member.size
            if size > UNPACKED_LIMIT:
                raise DossierError(_TOO_LARGE)
            if member.isfile():
                names.append(PurePosixPath(member.name).as_posix())
        archive.fileobj.to_end()
        "".join(names).encode()  # A name that is no text could not be shown or sent.
        return names, archive.pax_headers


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
