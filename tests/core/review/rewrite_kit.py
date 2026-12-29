from chitragupta.core import config
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.review._claim_span import span_at
from chitragupta.core.review.feedback.rewrite_place import selected_at
from chitragupta.core.review.feedback.rewrite import Ask

SYNC = "sample_dt_sync_2023"
SURVEY = "sample_dt_overview_2024"
FACTORY = "sample_dt_factory_2022"

SENTENCE = f"Threshold push matched\nthat volume by 71 percent [@{SYNC}]."
DRAFT = f"""# Twins

## Keeping it true

{SENTENCE} It drifts slowly.

## Other

It holds elsewhere [@{SURVEY}].
"""


def made(text=DRAFT, name="survey.md", **files):
    draft = config.DRAFTS_DIR / "dt" / name
    draft.parent.mkdir(parents=True, exist_ok=True)
    draft.write_text(text, encoding="utf-8")
    folder = dossier_dir(draft)
    folder.mkdir(parents=True, exist_ok=True)
    for stem, body in files.items():
        (folder / f"{stem}.md").write_text(body, encoding="utf-8")
    return draft


def block(key, **fields):
    return "\n".join([f"## `{key}`", "", *(f"{name}: {value}" for name, value in fields.items())])


def evidence(*blocks):
    return "\n\n".join(["# Kept evidence", *blocks]) + "\n"


def asking(draft, words, *, ground=False, instruction="Say it.", latest=None, refine=None):
    text = draft.read_text(encoding="utf-8")
    start = text.index(words)
    selected = selected_at(draft, text, span_at(text, start, start + len(words)))
    return Ask(selected, instruction, ground, latest, refine)
