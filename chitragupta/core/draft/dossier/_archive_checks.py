"""What `dossier restore` refuses to unpack, and how a backup of unknown origin is read."""

import contextlib
import itertools
import os
import sys
import tarfile
import zlib
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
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
# One part of a name: in bytes on Linux, in characters on macOS and Windows.
_PART_LIMIT = 255
_IN_CHARACTERS = sys.platform in ("darwin", "win32")
# In bytes: one header.
_HEADER_LIMIT = 65_536
# The global header is repeated for every file, so it is small and sets nothing of a file's own.
_GLOBAL_KEYS = 10
_GLOBAL_TEXT = 1_000
_A_FILES_OWN = ("path", "linkpath", "size", "GNU.sparse.")

_TOO_DEEP = "its headers are nested too deeply or need too much memory."
_WHOLE = "Refusing the whole archive."
_CHUNK = 1 << 20


@dataclass(frozen=True)
class Bounds:
    """A small file can hold more than the disk or the memory does, so a read stops at each of these
    before it goes on: bytes unpacked, files, bytes of memory for all names, characters of one name
    and folders it is under, then bytes of headers and lines in them, which cost time. `instead` is
    what the person is told.
    """

    unpacked: int
    files: int
    names: int
    name: int
    depth: int
    headers: int
    records: int
    instead: str

    def too_large(self) -> DossierError:
        return DossierError(
            f"It unpacks to more than 2 GB, so the rest was not read. {self.instead}"
        )

    def too_many(self) -> DossierError:
        return DossierError(
            f"It holds too many files, or too long names, to read safely. {self.instead}"
        )

    def too_long(self) -> DossierError:
        return DossierError(f"Its headers are too long to read safely. {self.instead}")


# A file someone sent, and the list, which reads every file it finds.
SENT = Bounds(
    unpacked=2_147_483_648,
    files=200_000,
    names=67_108_864,
    name=4_096,
    depth=100,
    headers=402_653_184,
    records=1_000_000,
    instead="In a terminal, `draft dossier restore` takes larger backups.",
)
# A person's own backup must always come back, so these are past what `export` writes in practice.
OWN = Bounds(
    unpacked=sys.maxsize,
    files=1_000_000,
    names=268_435_456,
    name=4_096,
    depth=256,
    headers=3_221_225_472,
    records=5_000_000,
    instead="Nothing was restored.",
)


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


def _takes(part: str) -> int:
    return len(part) if _IN_CHARACTERS else len(os.fsencode(part))


def _checked_name(member: tarfile.TarInfo, bounds: Bounds) -> str:
    name = PurePosixPath(member.name)
    if len(name.parts) > bounds.depth:
        raise bounds.too_many()
    if any(_takes(part) > _PART_LIMIT for part in name.parts):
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


def _check_folders(files: Mapping[str, str]) -> None:
    """`files` maps each name, case aside, to a file's own, or to nothing for a folder."""
    # Sorted so that what a folder holds comes right after its own name.
    for name, after in itertools.pairwise(sorted(files, key=lambda each: each.replace("/", "\0"))):
        if files[name] and after.startswith(f"{name}/"):
            raise _both(files[name])


def _emptied(member: tarfile.TarInfo) -> None:
    """Its header is applied by now, and may hold 64 KB that a kept member would keep too."""
    member.pax_headers = {}
    member.uname = member.gname = member.linkname = ""


def safe_members(archive: tarfile.TarFile, bounds: Bounds) -> Iterator[tuple[str, tarfile.TarInfo]]:
    """Each member under its plain name. Refuses the whole archive if any is unsafe, or if two could
    not both be written: a partially extracted backup looks like it worked.
    `extractall(filter="data")` repeats the traversal checks; this layer names *which* member was
    wrong and limits writes to our directories. Whole only once it is used up.
    """
    files: dict[str, str] = {}
    length = 0
    for count, member in enumerate(archive, start=1):
        _check_global(archive.pax_headers)
        length += sys.getsizeof(member.name)
        if count > bounds.files or length > bounds.names or len(member.name) > bounds.name:
            raise bounds.too_many()
        name = _checked_name(member, bounds)
        if name == _archive_tokens.MEMBER and name in files:
            raise DossierError(f"The archive holds {name} 2 times. {_WHOLE}")
        member.name = name  # One text for all that keep it.
        # Case aside: macOS and Windows would take the two for one.
        mine = name if member.isfile() else ""
        if bool(files.setdefault(name.casefold(), mine)) != bool(mine):
            raise _both(name)
        _emptied(member)
        yield name, member
    _check_folders(files)


class _Bounded:
    """`tarfile` seeks past what a file holds, so all it reads through here is headers."""

    def __init__(self, unpacked: GzipFile, bounds: Bounds) -> None:
        self._unpacked = unpacked
        self._bounds = bounds
        self._last = b""
        self.headers = 0
        self.records = 0
        self.tell = unpacked.tell
        self.close = unpacked.close

    def _check(self, to: int) -> None:
        if to > self._bounds.unpacked:
            raise self._bounds.too_large()

    def seek(self, to: int) -> None:
        self._check(to)
        self._unpacked.seek(to)

    def read(self, size: int) -> bytes:
        if size > _HEADER_LIMIT:
            raise tarfile.ReadError(_TOO_DEEP)
        self._last = self._unpacked.read(size)
        self.headers += size
        self.records += self._last.count(b"\n")
        if self.headers > self._bounds.headers or self.records > self._bounds.records:
            raise self._bounds.too_long()
        self._check(self.tell())
        return self._last

    def to_end(self) -> GzipFile:
        """As far as gzip's own sum, which alone shows damage after the last file. Returns the plain
        file, for reading what the members hold.
        """
        if self._last.strip(b"\0"):
            # `tarfile` takes a header it cannot read for the end, and drops what follows.
            raise tarfile.ReadError("one of its headers is damaged.")
        while self._unpacked.read(_CHUNK):
            self._check(self.tell())
        return self._unpacked


class _BoundedTar(tarfile.TarFile):
    @classmethod
    def taropen(cls, name, mode="r", fileobj=None, *, bounds=OWN, **kwargs) -> "_BoundedTar":
        return super().taropen(name, mode, _Bounded(fileobj, bounds), **kwargs)


def file_names(path: Path, *, check_log: bool = False) -> tuple[list[str], dict[str, str]]:
    """The names of the files a backup holds, and its global header. Unpacks nothing to disk."""
    names, log = [], None
    with _BoundedTar.open(path, mode="r:gz", bounds=SENT) as archive:
        for name, member in safe_members(archive, SENT):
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
            archive = stack.enter_context(_BoundedTar.open(path, mode="r:gz", bounds=OWN))
            members = [member for _, member in safe_members(archive, OWN)]
            archive.fileobj = archive.fileobj.to_end()
        except UNREADABLE as error:
            if isinstance(error, OSError) and error.filename is not None:
                raise  # The archive may be whole: `failures` names the permission to change.
            raise DossierError(
                f"The archive cannot be read, so nothing was restored: {why_unreadable(error)}"
            ) from error
        yield archive, members
