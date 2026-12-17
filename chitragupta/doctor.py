"""`python -m chitragupta.doctor`: the entry point docs/WINDOWS.md names."""

from chitragupta.cli.entry import launcher

main = launcher("chitragupta.cli.doctor", "doctor")

if __name__ == "__main__":
    raise SystemExit(main())
