"""The cells of a table row in a dossier file. A literal pipe in a cell is written `\\|`."""

import re

_ROW_SPLIT = re.compile(r"(?<!\\)\|")


def raw_cells(line: str) -> list[str]:
    """As the file has them, so a rewrite of one cell keeps the rest byte for byte."""
    return _ROW_SPLIT.split(line.strip().strip("|"))


def unescaped(cell: str) -> str:
    return cell.replace("\\|", "|")
