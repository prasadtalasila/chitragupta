"""What `dossier restore` refuses to unpack."""

import tarfile
from pathlib import PurePosixPath

from chitragupta.core.draft.dossier import DossierError, _archive_tokens

# The only top-level directories `restore` unpacks: a whitelist, so a
# hostile tarball cannot write elsewhere. Every root `bundle_members`
# emits must be here, or the whole archive is refused on restore.
ARCHIVE_ROOTS = ("drafts", "dossiers", "rendered", "review")


def checked_members(archive: tarfile.TarFile) -> list[tarfile.TarInfo]:
    """Every member, having refused the whole archive if any is unsafe.

    Wholesale: a partially extracted backup looks like it worked.
    `extractall(filter="data")` repeats the traversal checks; this layer
    names *which* member was wrong and limits writes to our directories.
    """
    checked: list[tarfile.TarInfo] = []
    for member in archive.getmembers():
        if not (member.isfile() or member.isdir()):
            raise DossierError(
                f"{member.name!r} is not a regular file or directory "
                "(a link or device node). Refusing the whole archive."
            )
        name = PurePosixPath(member.name)
        if member.name == _archive_tokens.MEMBER and member.isfile():
            checked.append(member)
            continue
        if name.is_absolute() or ".." in name.parts:
            raise DossierError(
                f"{member.name!r} escapes the extraction directory. Refusing the whole archive."
            )
        if not name.parts or name.parts[0] not in ARCHIVE_ROOTS:
            raise DossierError(
                f"{member.name!r} is not under {'/, '.join(ARCHIVE_ROOTS)}/. "
                "Refusing the whole archive."
            )
        checked.append(member)
    return checked
