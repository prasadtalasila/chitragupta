"""`python -m chitragupta.profile`: the entry point the webapp and skills invoke."""

from chitragupta.cli.entry import launcher

main = launcher("chitragupta.cli.profile", "profile")

if __name__ == "__main__":
    raise SystemExit(main())
