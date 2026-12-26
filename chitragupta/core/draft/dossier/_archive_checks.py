"""What `dossier restore` refuses to unpack, and how a backup of unknown origin is read."""

import contextlib
import itertools
import sys
import tarfile
import zlib
from collections.abc import Iterator, Mapping
from gzip import GzipFile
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
# A small file can unpack to more than the disk or the memory holds, so a read stops at each of
# these before it goes on. In bytes: all of it (not for `restore`, whose user may have a large
# backup), its headers, and one header.
UNPACKED_LIMIT = 2_147_483_648
_HEADERS_LIMIT = 134_217_728
_HEADER_LIMIT = 65_536
# In characters: all names, one name, and one part of it, which no file system takes longer. Then
# how deep a name goes.
_NAMES_LIMIT = 8_388_608
_NAME_LIMIT = 4_096
_PART_LIMIT = 255
_DEPTH_LIMIT = 100
# The global header is repeated for every file, so it is small and sets nothing of a file's own.
_GLOBAL_KEYS = 10
_GLOBAL_TEXT = 1_000
_A_FILES_OWN = ("path", "linkpath", "size", "GNU.sparse.")

_TOO_LARGE = "It unpacks to more than 2 GB, so the rest was not read."
_TOO_DEEP = "its headers are nested too deeply or need too much memory."
_WHOLE = "Refusing the whole archive."
_CHUNK = 1 << 20


def why_unreadable(error: BaseException) -> str:
    if isinstance(error, (RecursionError, MemoryError)):
        return _TOO_DEEP
    # An OSError's own text names the full path.
    return getattr(error, "strerror", None) or str(error)


def _check_global(headers: Mapping[str, str]) -> None:
    if any(key.startswith(_A_FILES_OWN) for key in headers):
        raise tarfile.ReadError("its global header sets a file's own name or size.")
    text = sum(len(key) + len(value) for key, value in headers.items())
    if len(headers) > _GLOBAL_KEYS or text > _GLOBAL_TEXT:
        raise tarfile.ReadError(_TOO_DEEP)


def _is_plain(member: tarfile.TarInfo) -> bool:
    """A sparse file's size is only claimed, so it could unpack to anything."""
    sparse = member.issparse() or any(key.startswith("GNU.sparse.") for key in member.pax_headers)
    return (member.isfile() or member.isdir()) and member.size >= 0 and not sparse


def _checked_name(member: tarfile.TarInfo) -> str:
    name = PurePosixPath(member.name)
    too_long = len(member.name) > _NAME_LIMIT or len(name.parts) > _DEPTH_LIMIT
    if too_long or any(len(part) > _PART_LIMIT for part in name.parts):
        raise DossierError(f"{member.name[:60]!r}... is too long a name for a file. {_WHOLE}")
    if not _is_plain(member):
        raise DossierError(
            f"{member.name!r} is not a regular file or directory "
            f"(a link, a device node or a sparse file). {_WHOLE}"
        )
    if member.name == _archive_tokens.MEMBER and member.isfile():
        return member.name
    if "\0" in member.name:
        raise DossierError(f"{member.name!r} is not a file name. {_WHOLE}")
    if name.is_absolute() or ".." in name.parts:
        raise DossierError(f"{member.name!r} escapes the extraction directory. {_WHOLE}")
    if not name.parts or name.parts[0] not in ARCHIVE_ROOTS:
        raise DossierError(f"{member.name!r} is not under {'/, '.join(ARCHIVE_ROOTS)}/. {_WHOLE}")
    if member.isfile() and len(name.parts) == 1:
        raise _both(member.name)
    return name.as_posix()


def _both(name: str) -> DossierError:
    return DossierError(f"{name!r} is a file and a folder in the archive. {_WHOLE}")


def _check_folders(held: Mapping[str, bool]) -> None:
    # Sorted so that what a folder holds comes right after its own name.
    for name, after in itertools.pairwise(sorted(held, key=lambda each: each.replace("/", "\0"))):
        if held[name] and after.startswith(f"{name}/"):
            raise _both(name)


def safe_members(archive: tarfile.TarFile) -> Iterator[tuple[str, tarfile.TarInfo]]:
    """Each member under its plain name. Refuses the whole archive if any is unsafe, or if two could
    not both be written: a partially extracted backup looks like it worked.
    `extractall(filter="data")` repeats the traversal checks; this layer names *which* member was
    wrong and limits writes to our directories. Whole only once it is used up.
    """
    held: dict[str, bool] = {}
    length = 0
    for member in archive:
        _check_global(archive.pax_headers)
        length += len(member.name)
        if length > _NAMES_LIMIT:
            raise tarfile.ReadError(_TOO_DEEP)
        name = _checked_name(member)
        if name == _archive_tokens.MEMBER and name in held:
            raise DossierError(f"The archive holds {name} 2 times. {_WHOLE}")
        if held.setdefault(name, member.isfile()) != member.isfile():
            raise _both(name)
        yield name, member
    _check_folders(held)


class _Bounded:
    """`tarfile` seeks past what a file holds, so all it reads through here is headers."""

    def __init__(self, unpacked: GzipFile, most: int) -> None:
        self._unpacked = unpacked
        self._most = most
        self._headers = 0
        self._last = b""
        self.tell = unpacked.tell
        self.close = unpacked.close

    def seek(self, to: int) -> None:
        if to > self._most:
            raise DossierError(_TOO_LARGE)
        self._unpacked.seek(to)

    def read(self, size: int) -> bytes:
        self._headers += size
        if size > _HEADER_LIMIT or self._headers > _HEADERS_LIMIT:
            raise tarfile.ReadError(_TOO_DEEP)
        self._last = self._unpacked.read(size)
        return self._last

    def to_end(self) -> GzipFile:
        """As far as gzip's own sum, which alone shows damage after the last file. Returns the plain
        file, for reading what the members hold.
        """
        if self._last.strip(b"\0"):
            # `tarfile` takes a header it cannot read for the end, and drops what follows.
            raise tarfile.ReadError("one of its headers is damaged.")
        while self._unpacked.read(_CHUNK):
            if self.tell() > self._most:
                raise DossierError(_TOO_LARGE)
        return self._unpacked


class _BoundedTar(tarfile.TarFile):
    @classmethod
    def taropen(cls, name, mode="r", fileobj=None, *, most=sys.maxsize, **kwargs) -> "_BoundedTar":
        return super().taropen(name, mode, _Bounded(fileobj, most), **kwargs)


def file_names(path: Path, *, check_log: bool = False) -> tuple[list[str], dict[str, str]]:
    """The names of the files a backup holds, and its global header. Unpacks nothing to disk."""
    names, log = [], None
    with _BoundedTar.open(path, mode="r:gz", most=UNPACKED_LIMIT) as archive:
        for name, member in safe_members(archive):
            archive.members.clear()
            if member.isfile():
                name.encode()  # A name that is no text could not be shown or sent.
                names.append(name)
            if name == _archive_tokens.MEMBER:
                log = member
        archive.fileobj = archive.fileobj.to_end()
        if check_log and log is not None:
            _archive_tokens.check(archive, log)
        return names, archive.pax_headers


@contextlib.contextmanager
def checked_archive(path: Path) -> Iterator[tuple[tarfile.TarFile, list[tarfile.TarInfo]]]:
    """The archive and its members, once all of it has been read and found safe: only then may a
    caller write anything.
    """
    if not path.is_file():
        raise NotFound(f"No such archive: {path}")
    with contextlib.ExitStack() as stack:
        try:
            archive = stack.enter_context(_BoundedTar.open(path, mode="r:gz"))
            members = [member for _, member in safe_members(archive)]
            archive.fileobj = archive.fileobj.to_end()
        except UNREADABLE as error:
            if isinstance(error, OSError) and error.filename is not None:
                raise  # The archive may be whole: `failures` names the permission to change.
            raise DossierError(
                f"The archive cannot be read, so nothing was restored: {why_unreadable(error)}"
            ) from error
        yield archive, members
