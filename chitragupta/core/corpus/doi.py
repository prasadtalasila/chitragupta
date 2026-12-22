"""A DOI as it is written, and without its prefix.

Standard library only: `corpus citations` runs under bare python3, while
`dedup` needs bibtexparser.
"""

import re

_PREFIX = re.compile(r"^(?:https?://(?:dx\.)?doi\.org/)?(?:doi:\s*)?", re.IGNORECASE)


def bare_doi(doi: str) -> str:
    """The DOI without its `doi:` or doi.org URL prefix, its case kept.
    Nothing is fetched."""
    return _PREFIX.sub("", doi.strip(), count=1)
