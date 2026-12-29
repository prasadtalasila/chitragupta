"""`python -m chitragupta.config`: the form a `--json` document's `command` names."""

from chitragupta.cli.entry import launcher

main = launcher("chitragupta.cli.config", "config")

if __name__ == "__main__":
    raise SystemExit(main())
