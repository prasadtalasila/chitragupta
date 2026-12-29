"""The one hash behind every finding and agenda-item id. Filed reports and accepted records hold
these ids, so another separator, length or digest would orphan them.
"""

import hashlib


def finding_id(*parts: object) -> str:
    return hashlib.sha256("\x00".join(map(str, parts)).encode()).hexdigest()[:12]
