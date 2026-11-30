"""`python -m chitragupta.install`: kept working beside `chitragupta install`."""

from chitragupta.cli.install import main

if __name__ == "__main__":
    raise SystemExit(main())
