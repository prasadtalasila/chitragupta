"""How much of a backup is read before it is refused."""

import sys
from dataclasses import dataclass

from chitragupta.core.draft.dossier_files import DossierError


@dataclass(frozen=True)
class Bounds:
    """A small file can hold more than the disk or the memory does, so a read stops at each of these
    before it goes on: gzip members, of which `export` writes one, bytes unpacked, files, bytes of
    memory for all names, parts in all names, folders in all, characters of one name and folders it
    is under, then bytes of headers and lines in them, which cost time. `instead` is what the person
    is told.
    """

    members: int
    unpacked: int
    files: int
    names: int
    parts: int
    folders: int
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

    def too_deep(self) -> DossierError:
        return DossierError(f"Its files are in too many folders to read safely. {self.instead}")

    def too_cut(self) -> DossierError:
        return DossierError(f"It is made of too many gzip parts to read safely. {self.instead}")

    def too_long(self) -> DossierError:
        return DossierError(f"Its headers are too long to read safely. {self.instead}")


# A file someone sent, and the list, which reads every file it finds.
SENT = Bounds(
    members=4,
    unpacked=2_147_483_648,
    files=200_000,
    names=67_108_864,
    parts=3_000_000,
    folders=420_000,
    name=4_096,
    depth=100,
    headers=402_653_184,
    records=1_000_000,
    instead="In a terminal, `draft dossier restore` takes larger backups.",
)
# A person's own backup must always come back, so these are past what `export` writes in practice.
OWN = Bounds(
    members=100_000,
    unpacked=sys.maxsize,
    files=1_000_000,
    names=268_435_456,
    parts=20_000_000,
    folders=sys.maxsize,
    name=4_096,
    depth=256,
    headers=3_221_225_472,
    records=5_000_000,
    instead="Nothing was restored.",
)
