"""`python -m chitragupta.figure`: the entry point the figure-drawer skill invokes."""

from chitragupta.cli.entry import launcher

main = launcher("chitragupta.cli.figure", "figure")

if __name__ == "__main__":
    raise SystemExit(main())
