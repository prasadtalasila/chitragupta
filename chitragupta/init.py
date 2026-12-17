"""`python -m chitragupta.init`: the entry point the skill bench scaffolds with."""

from chitragupta.cli.entry import launcher

main = launcher("chitragupta.cli.init", "init")

if __name__ == "__main__":
    raise SystemExit(main())
