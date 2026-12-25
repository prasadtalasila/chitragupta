import json

from chitragupta.core._journal_steps import _relative, journal_dir

REFUSED = (
    "{what} was refused: an unfinished carry, Undo or rollback ({journal}) still has files to "
    "place here. The next carry, Undo or rollback on the draft, or the next webapp start, "
    "finishes it. Nothing was written."
)


def unfinished(*paths, txid="tx"):
    steps = [{"op": "write", "path": _relative(path)} for path in paths]
    journal_dir().mkdir(parents=True, exist_ok=True)
    journal = journal_dir() / f"{txid}.committed.json"
    journal.write_text(json.dumps({"steps": steps}), encoding="utf-8")
    return journal


def refused(what, txid="tx"):
    return REFUSED.format(what=what, journal=_relative(journal_dir() / f"{txid}.committed.json"))
