"""Imports nothing at module level, so a Ctrl-C while the package loads is a line too."""


def main(argv=None) -> int:
    try:
        from chitragupta.cli.main import main as run

        return run(argv)
    except KeyboardInterrupt:
        from chitragupta.cli.entry import interrupted

        return interrupted()
