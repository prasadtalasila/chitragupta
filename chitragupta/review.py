"""`python -m chitragupta.review`: the entry point skills and hooks invoke."""

from chitragupta.cli.entry import launcher

main = launcher("chitragupta.cli.review", "review")

if __name__ == "__main__":
    raise SystemExit(main())
