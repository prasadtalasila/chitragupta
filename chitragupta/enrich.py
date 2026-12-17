"""`python -m chitragupta.enrich`: the enrichment layer's entry point."""

from chitragupta.cli.entry import launcher

main = launcher("chitragupta.cli.enrich", "enrich")

if __name__ == "__main__":
    raise SystemExit(main(configure_logging=True))
