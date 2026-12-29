"""What `dossier restore` refuses to unpack, and how a backup of unknown origin is read."""

import contextlib
import itertools
import os
import sys
import tarfile
import zlib
from collections.abc import Callable, Iterator, Mapping
from io import BufferedReader
from pathlib import Path, PurePosixPath

from chitragupta.core.draft.dossier import _archive_gzip, _archive_portable, _archive_tokens
from chitragupta.core.draft.dossier_files import DossierError
from chitragupta.core.draft.dossier._archive_portable import quoted
from chitragupta.core.draft.dossier._archive_bounds import OWN, SENT, Bounds
from chitragupta.core.printable import printable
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
        raise DossierError(f"{quoted(member.name[:60])}... is too long a name for a file. {_WHOLE}")
    if not _is_plain(member):
        raise DossierError(
            f"{quoted(member.name)} is not a regular file or directory "
            f"(a link, a device node or a sparse file). {_WHOLE}"
        )
    if member.name == _archive_tokens.MEMBER and member.isfile():
        return member.name
    _archive_portable.refuse_unfit(member.name)
    if not name.parts or name.parts[0] not in ARCHIVE_ROOTS:
        raise DossierError(
            f"{quoted(member.name)} is not under {'/, '.join(ARCHIVE_ROOTS)}/. {_WHOLE}"
        )
    if member.isfile() and len(name.parts) == 1:
        raise _both(member.name)
    return name.as_posix()


def _both(name: str) -> DossierError:
    return DossierError(f"{quoted(name)} is a file and a folder in the archive. {_WHOLE}")


def _new_folders(name: str, before: str) -> int:
    """How many of the folders above `name` are not above `before`, nor `before` itself."""
    above, others = name.split("/")[:-1], before.split("/")
    shared = itertools.takewhile(lambda pair: pair[0] == pair[1], zip(above, others))
    return len(above) - sum(1 for _ in shared)


def _check_folders(files: Mapping[str, str], bounds: Bounds) -> None:
    """`files` maps each name, case aside, to a file's own, or to nothing for a folder."""
    folders = 0
    # Sorted so that what a folder holds comes right after its own name.
    ordered = sorted(files, key=lambda each: each.replace("/", "\0"))
    for before, name in itertools.pairwise(["", *ordered]):
        if before and files[before] and name.startswith(f"{before}/"):
            raise _both(files[before])
        folders += _new_folders(name, before)
        # Once restored, each is looked at again before the next restore.
        if folders > bounds.folders:
            raise bounds.too_deep()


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
    length = parts = 0
    one_case = _archive_portable.ignores_case()
    for count, member in enumerate(archive, start=1):
        _check_global(archive.pax_headers)
        length += sys.getsizeof(member.name)
        if count > bounds.files or length > bounds.names or len(member.name) > bounds.name:
            raise bounds.too_many()
        # As written, not as `PurePosixPath` keeps them: `./` and `//` cost as much to take apart.
        parts += member.name.count("/") + 1
        if parts > bounds.parts:
            raise bounds.too_deep()
        name = _checked_name(member, bounds)
        if name == _archive_tokens.MEMBER and name in files:
            raise DossierError(f"The archive holds {name} 2 times. {_WHOLE}")
        member.name = name  # One text for all that keep it.
        # Case aside: macOS and Windows would take the two for one.
        mine = name if member.isfile() else ""
        before = files.setdefault(name.lower(), mine)
        if bool(before) != bool(mine):
            raise _both(name)
        if one_case and before != mine:
            _archive_portable.refuse_twins(name, before)
        _emptied(member)
        yield name, member
    _check_folders(files, bounds)


class _Bounded:
    """`tarfile` seeks past what a file holds, so all it reads through here is headers."""

    def __init__(self, unpacked: BufferedReader, bounds: Bounds) -> None:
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

    def to_end(self) -> BufferedReader:
        """As far as gzip's own sum, which alone shows damage after the last file. Returns the plain
        file, for reading what the members hold.
        """
        if self._last.strip(b"\0"):
            # `tarfile` takes a header it cannot read for the end, and drops what follows.
            raise tarfile.ReadError("one of its headers is damaged.")
        while self._unpacked.read(_CHUNK):
            self._check(self.tell())
        return self._unpacked


def _untimed() -> None:
    pass


class _BoundedTar(tarfile.TarFile):
    @classmethod
    def gzopen(
        cls, name, mode="r", fileobj=None, compresslevel=9, *, bounds=OWN, tick=_untimed, **kwargs
    ) -> "_BoundedTar":
        with contextlib.ExitStack() as stack:
            unpacked = _archive_gzip.unpacked(name, bounds.members, bounds.too_cut, tick)
            stack.callback(unpacked.close)
            archive = cls(name, mode, _Bounded(unpacked, bounds), **kwargs)
            stack.pop_all()
        return archive

    def __exit__(self, *raised) -> None:
        super().__exit__(*raised)
        self.fileobj.close()  # Which `tarfile` leaves to whoever opened it.


def file_names(
    path: Path, *, check_log: bool = False, tick: Callable[[], None] = _untimed
) -> tuple[list[str], dict[str, str]]:
    """The names of the files a backup holds, and its global header. Unpacks nothing to disk. `tick`
    is called at least once in every short step, and may raise.
    """
    names, log = [], None
    with _BoundedTar.open(path, mode="r:gz", bounds=SENT, tick=tick) as archive:
        for name, member in safe_members(archive, SENT):
            archive.members.clear()
            if member.isfile():
                name.encode()  # A name that is no text could not be shown or sent.
                names.append(name)
            if name == _archive_tokens.MEMBER:
                log = member
        archive.fileobj = archive.fileobj.to_end()
        if check_log and log is not None:
            _archive_tokens.check(archive, log, tick)
        return names, archive.pax_headers


@contextlib.contextmanager
def checked_archive(path: Path) -> Iterator[tuple[tarfile.TarFile, list[tarfile.TarInfo]]]:
    """The archive and its members, once all of it has been read and found safe: only then may a
    caller write anything.
    """
    if not path.is_file():
        raise NotFound(f"No such archive: {printable(str(path))}")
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
