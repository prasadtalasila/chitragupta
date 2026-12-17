"""`python -m chitragupta.draft`: the entry point skills and hooks invoke."""

from chitragupta.cli.entry import launcher

main = launcher("chitragupta.cli.draft", "draft")

if __name__ == "__main__":
    raise SystemExit(main())
