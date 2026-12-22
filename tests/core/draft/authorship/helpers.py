import hashlib
import json
import shutil
from contextlib import contextmanager
from unittest import mock

from chitragupta.core import config
from chitragupta.core.draft.authorship import _store, labelled, person_step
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


def add_lines(draft, name, entries):
    path = _store.folder(draft) / "journal" / f"{name}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.writelines(json.dumps(entry) + "\n" for entry in entries)


def _journals(draft):
    return {path.stem: journal(draft, path.stem) for path in _store.journal_files(draft)}


def _put_back(draft, text, kept):
    write(draft, text)
    shutil.rmtree(_store.folder(draft), ignore_errors=True)
    if kept.is_dir():
        shutil.copytree(kept, _store.folder(draft))


def apart(draft, *steps, record=person_step):
    """Each `(name, text)` recorded on a copy of its own, then every journal
    line brought together, as a shared repository would. The draft is left as
    it was before."""
    text = draft.read_text(encoding="utf-8")
    kept = draft.with_name(f"{draft.stem}-kept")
    if _store.folder(draft).is_dir():
        shutil.copytree(_store.folder(draft), kept)
    before = {entry["id"] for held in _journals(draft).values() for entry in held}
    made = []
    for second, (name, after) in enumerate(steps):
        write(draft, after)
        with writing_as(name):
            record(draft)
        for file, held in _journals(draft).items():
            new = [entry for entry in held if entry["id"] not in before]
            made.append((file, [entry | {"at": f"2030-01-01T00:00:0{second}Z"} for entry in new]))
        _put_back(draft, text, kept)
    for file, entries in made:
        add_lines(draft, file, entries)
    shutil.rmtree(kept, ignore_errors=True)
