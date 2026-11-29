"""`python -m chitragupta.sync`: removed in 5.2.0, so it refuses with exit 64."""

from chitragupta.cli.corpus.sync import refuse_direct_invocation

if __name__ == "__main__":
    raise SystemExit(refuse_direct_invocation())
