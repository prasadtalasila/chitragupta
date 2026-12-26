import gzip
import io
import tarfile


def tar_of(path, *members, header=None):
    with tarfile.open(path, "w:gz", format=tarfile.PAX_FORMAT, pax_headers=header) as tar:
        for member in members:
            info = tarfile.TarInfo(member) if isinstance(member, str) else member
            tar.addfile(info, io.BytesIO())
    return path


def cut(path):
    path.write_bytes(path.read_bytes()[:-20])


def wrong_sum(path):
    raw = bytearray(path.read_bytes())
    raw[-8] ^= 255
    path.write_bytes(raw)


def nested(path):
    with tarfile.open(path, "w:gz") as tar:
        for _ in range(3000):
            info = tarfile.TarInfo("././@LongLink")
            info.type, info.size = tarfile.GNUTYPE_LONGNAME, 2
            tar.addfile(info, io.BytesIO(b"x\0"))


def headers_only(path, *members):
    with gzip.open(path, "wb") as out:
        for member in members:
            out.write(member.tobuf(tarfile.PAX_FORMAT))


def huge(path, name="drafts/topic/survey.md", size=3 << 30):
    member = tarfile.TarInfo(name)
    member.size = size
    headers_only(path, member)


def tar_with(path, held):
    with tarfile.open(path, "w:gz") as tar:
        for name, data in held.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return path
