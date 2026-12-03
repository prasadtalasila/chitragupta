import sys

from tests.webapp._papers import KEYS, write, write_collections, write_long


def main(argv: list[str]) -> int:
    if argv[:1] == ["--long"]:
        write_long(argv[1])
        return 0
    write(tuple(argv) or KEYS)
    write_collections()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
