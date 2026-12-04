import re

from chitragupta.core.corpus.enrich.run import STAGE_ORDER
from tests.conftest import REPO_ROOT

OPTIONS = REPO_ROOT / "frontend" / "src" / "jobs" / "options.ts"


def test_the_pages_stages_are_the_clis_in_its_order():
    found = re.search(r"export const STAGES = \[([^\]]*)\] as const;", OPTIONS.read_text("utf-8"))
    assert re.findall(r'"([^"]+)"', found.group(1)) == STAGE_ORDER
