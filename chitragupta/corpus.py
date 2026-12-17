"""`python -m chitragupta.corpus`: the entry point skills and hooks invoke."""

from chitragupta.cli.entry import launcher

main = launcher("chitragupta.cli.corpus", "corpus")

if __name__ == "__main__":
    raise SystemExit(main())
