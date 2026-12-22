import hashlib
import json
from contextlib import contextmanager
from unittest import mock

from chitragupta.core import config
from chitragupta.core.draft.authorship import _store, labelled
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._versions import AGENT_RUN, RunMark, take

TEN = "one two three four five six seven eight nine ten"
PERSON = {"person": "person"}


def agent(run="r1", skill="survey-writer"):
    return {"agent": run, "skill": skill, "harness": "codex", "session": "s1", "for": "person"}


def make_draft(text="", name="ch.md"):
    path = config.DRAFTS_DIR / "book" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if text:
        write(path, text)
    dossier_dir(path).mkdir(parents=True, exist_ok=True)
    (dossier_dir(path) / "scope.md").write_text("scope\n", encoding="utf-8")
    return path


def write(draft, text):
    draft.write_bytes(text.encode("utf-8"))


def old_checkpoint(draft, phase, skill=None, session="s1"):
    run = RunMark(phase=phase, skill=skill, harness="codex", session=session)
    return take(draft, trigger=AGENT_RUN, with_dossier=True, run=run)


def by_author(found):
    counts = {}
    for author in found.labels.authors:
        counts[author] = counts.get(author, 0) + 1
    return counts


def shares_of(draft):
    found = by_author(labelled(draft, []))
    return found.get("person", 0), sum(n for who, n in found.items() if who != "person")


def tree(folder):
    return {
        path.relative_to(folder).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in folder.rglob("*")
        if path.is_file()
    }


@contextmanager
def writing_as(name):
    with mock.patch.object(config, "AUTHOR_ID", name):
        yield


def journal(draft, name="person"):
    path = _store.folder(draft) / "journal" / f"{name}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
