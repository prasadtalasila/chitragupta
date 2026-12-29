"""A bundle's `tokens.jsonl`: the token-log lines naming its drafts.

`content/tokens.jsonl` lives outside every dossier so a rollback cannot rewind it. Restore appends
the lines the project's log does not already hold, and never extracts the member over the log.
"""

import contextlib
import hashlib
import io
import json
import tarfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import PurePosixPath

from chitragupta.core.draft.dossier_files import DossierError
from chitragupta.core.policy.scope import DRAFT_SUFFIXES
from chitragupta.core.tokens import _log
from chitragupta.core.tokens._attribute import text_fields_ok

MEMBER = _log.LOG_NAME
# For a backup someone sent: bytes, lines, and bytes of one line.
LOG_LIMIT = 16_777_216
LOG_LINES = 250_000
LOG_LINE = 65_536


@dataclass
class TokenPlan:
    add: list[dict] = field(default_factory=list)
    present: int = 0


def _drafts(names: list[str]) -> set[str]:
    found = set()
    for name in names:
        relative = PurePosixPath(name)
        if relative.parts[0] == "drafts" and relative.suffix in DRAFT_SUFFIXES:
            if "figures" not in relative.parts:
                found.add(relative.relative_to("drafts").as_posix())
    return found


def add_bytes(archive: tarfile.TarFile, name: str, data: bytes) -> None:
    info = tarfile.TarInfo(name)
    info.size = len(data)
    archive.addfile(info, io.BytesIO(data))


def add_member(archive: tarfile.TarFile, names: list[str]) -> int:
    drafts = _drafts(names)
    lines = [
        row for row in _log.rows() if isinstance(row.get("draft"), str) and row["draft"] in drafts
    ]
    if not lines:
        return 0
    data = "".join(json.dumps(row, separators=(",", ":")) + "\n" for row in lines).encode()
    add_bytes(archive, MEMBER, data)
    return len(lines)


def _number(value: int | float) -> int | float:
    try:
        written = float(value) + 0.0  # -0.0 is 0.
    except OverflowError:
        return value
    return written if written == value else value


def _plain(value: object) -> object:
    if isinstance(value, dict):
        return {key: _plain(held) for key, held in value.items()}
    if isinstance(value, list):
        return [_plain(held) for held in value]
    return _number(value) if isinstance(value, (int, float)) else value


def _same(row: dict) -> bytes:
    """One digest for all rows Python calls equal: key order aside, and 1, 1.0 and true alike. A
    digest, since a hostile log can give many numbers one hash. No number is written out: 1e308 is
    longer than its own line then.
    """
    return hashlib.sha256(json.dumps(_plain(row), sort_keys=True).encode()).digest()


def _parsed(raw: bytes) -> Iterator[tuple[dict, bytes]]:
    """Each row with its `_same`."""
    for number, line in enumerate(io.BytesIO(raw), start=1):
        same = None
        try:
            row = json.loads(line)
            if isinstance(row, dict) and text_fields_ok(row):
                same = _same(row)
        except (ValueError, RecursionError):
            pass
        if same is None:
            raise DossierError(
                f"{MEMBER} line {number} in the archive is not a token record. "
                "Refusing the whole archive."
            )
        yield row, same


def _read(archive: tarfile.TarFile, member: tarfile.TarInfo) -> bytes:
    return archive.extractfile(member).read()  # a regular file: `safe_members` saw to it


def _too_long(raw: bytes) -> bool:
    return any(
        number > LOG_LINES or len(line) > LOG_LINE
        for number, line in enumerate(io.BytesIO(raw), start=1)
    )


def check(archive: tarfile.TarFile, member: tarfile.TarInfo, tick: Callable[[], None]) -> None:
    """Refuses what `plan` would, before the backup is kept."""
    raw = b"" if member.size > LOG_LIMIT else _read(archive, member)
    if member.size > LOG_LIMIT or _too_long(raw):
        raise DossierError(
            f"{MEMBER} in the archive is larger than a token log gets: 16 MB, 250,000 lines, or "
            "64 KB in one line. In a terminal, `draft dossier restore` takes a larger one."
        )
    for _ in _parsed(raw):
        tick()


def plan(archive: tarfile.TarFile, member: tarfile.TarInfo | None) -> TokenPlan:
    if member is None:
        return TokenPlan()
    seen = set()
    for row in _log.rows():
        with contextlib.suppress(RecursionError):  # Too deep to be a row of `_parsed`.
            seen.add(_same(row))
    found = TokenPlan()
    for row, same in _parsed(_read(archive, member)):
        if same in seen:
            found.present += 1
        else:
            seen.add(same)
            found.add.append(row)
    return found


def lines_in(archive_path) -> int:
    with tarfile.open(archive_path, "r:gz") as archive:
        try:
            member = archive.getmember(MEMBER)
        except KeyError:
            return 0
        return len(_read(archive, member).splitlines())
