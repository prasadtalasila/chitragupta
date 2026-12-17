"""`python -m chitragupta.install`: kept working beside `chitragupta install`."""

from chitragupta.cli.entry import launcher

main = launcher("chitragupta.cli.install", "install")

if __name__ == "__main__":
    raise SystemExit(main())
