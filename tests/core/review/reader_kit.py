import json

import pytest

from chitragupta.core import config
from chitragupta.core.draft.dossier import READER_JSON, dossier_dir
from chitragupta.core.review import report_path
from chitragupta.core.review.reader import build_reader
from chitragupta.core.review.reader.marking import build_reader_known
from tests.conftest import add_citable

KEY = "sample_dt_sync_2023"
CARD = """# Mine

## Reader
An engineer.

## Use freely
- calculus

## Explain at first use
- broker
"""
DRAFT = f"""# Twins

## Cost

A cold-path report should not be reading a message broker [@{KEY}]. The state machine waits.

| Load | Rate |
|---|---|
| 10 MB a day | 926 bit/s and 12 s |

```python
def poll():
    return sensor.read()
```

### Money

It is cheap.

## Other

A sentence in another section. A second one here.
"""


def made_card(name="mine", text=CARD):
    path = config.READER_CARDS_DIR / f"{name}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def made_draft(text=DRAFT, name="dt/survey.md"):
    draft = config.DRAFTS_DIR / name
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(text, encoding="utf-8")
    dossier_dir(draft).mkdir(parents=True, exist_ok=True)
    return draft


@pytest.fixture
def draft(ledger_con):
    add_citable(ledger_con, KEY, title=KEY)
    made_card()
    return made_draft()


def handoff(draft):
    return dossier_dir(draft) / READER_JSON


def report_json(draft):
    return report_path(draft, "reader", "json")


def wording(quote="a message broker", term="broker", **more):
    said = {"kind": "wording", "quote": quote, "why": "New to this reader.", "fix": "a relay"}
    return {**said, "term": term, "rule": "Explain at first use.", **more}


def correction(quote="926 bit/s", **more):
    return {"kind": "correction", "quote": quote, "why": "It is 920.", "fix": "920 bit/s", **more}


def hand_over(draft, findings, section=None, **more):
    raw = {"section": section, "findings": findings, **more}
    handoff(draft).write_text(json.dumps(raw), encoding="utf-8")


def read_as(draft, findings, card="mine", section=None, alone=False, hand=None, **more):
    hand_over(draft, findings, section, **more, **(hand or {}))
    return build_reader(draft, card=card, alone=alone, formats=("md",))


def uses_freely(word, card="mine"):
    path = config.READER_CARDS_DIR / f"{card}.md"
    text = path.read_text(encoding="utf-8").replace(f"- {word}\n", "")
    made_card(card, text.replace("## Use freely\n", f"## Use freely\n- {word}\n"))


def described(draft, text="An engineer."):
    path = dossier_dir(draft) / "scope.md"
    path.write_text(f"# Scope\n\n## Reader\n\n{text}\n\n## Covers\n", encoding="utf-8")
    return path


def marks(draft, *, card="mine", **which):
    return build_reader_known(draft, card=card, **which)


def filed_ids(payload):
    return [found["id"] for found in payload["findings"]]


def why_settled(payload):
    return {key: why["by"] or why["how"] for key, why in payload["settled"].items()}


def shown(draft):
    return build_reader(draft)


def quotes_of(payload, card=None):
    gone = payload["gone"]
    return [
        f["quote"] for f in payload["findings"] if card in (None, f["card"]) and f["id"] not in gone
    ]
