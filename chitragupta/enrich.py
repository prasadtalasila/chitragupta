"""`python -m chitragupta.enrich`: the enrichment layer's entry point."""

from chitragupta.cli.enrich import main

if __name__ == "__main__":
    raise SystemExit(main(configure_logging=True))
