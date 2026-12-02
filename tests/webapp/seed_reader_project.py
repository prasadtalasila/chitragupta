import sys

from tests.webapp._papers import KEYS, write


def main(argv: list[str]) -> int:
    write(tuple(argv) or KEYS)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
