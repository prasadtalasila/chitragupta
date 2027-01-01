"""The `[checks]` table. tests/core/test_settings_list.py holds each entry to what `core/config.py`
reads.
"""

from chitragupta.core.settings.spec import Setting as S

SETTINGS = (
    S(
        "checks",
        "workers",
        "CHECKS_WORKERS",
        "int",
        3,
        "Processes the webapp runs its checks in",
        minimum=2,
    ),
    S(
        "checks",
        "slow_workers",
        "CHECKS_SLOW_WORKERS",
        "int",
        2,
        "How many of those a slow check may take",
        minimum=1,
    ),
)
