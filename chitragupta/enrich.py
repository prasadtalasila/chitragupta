"""`python -m chitragupta.enrich`: the enrichment layer's entry point."""

from chitragupta.core.corpus.enrich.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main(configure_logging=True))
