import sys

from tests.webapp._papers import (
    KEYS,
    name_collection,
    write,
    write_collections,
    write_long,
    write_paragraphs,
)


def main(argv: list[str]) -> int:
    if argv[:1] == ["--long"]:
        write_long(argv[1])
        return 0
    if argv[:1] == ["--collection-name"]:
        name_collection(argv[1], argv[2])
        return 0
    paragraphs = argv[:1] == ["--paragraphs"]
    keys = argv[2:] if paragraphs else argv
    write(tuple(keys) or KEYS)
    write_collections()
    if paragraphs:
        write_paragraphs(argv[1])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
