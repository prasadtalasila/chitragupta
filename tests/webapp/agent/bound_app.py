import os
import shutil

from chitragupta.core import config
from chitragupta.core.policy import scope
from tests.conftest import REPO_ROOT
from tests.webapp._papers import FACTORY, OVERVIEW, SYNC, write
from tests.webapp.agent.agent_app import TAB, make_agent

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
PASSING = "content/drafts/twin-basics/ch-staleness.md"
FAILING = "content/drafts/dt-overview/survey.md"
OTHER = "content/drafts/dt-overview/staleness-tutorial.md"
NEW = "content/drafts/fresh/notes.md"
OLD_TEXT = "# Synchronisation and Staleness"
NEW_TEXT = "# Synchronisation, and Staleness"


def bound_agent(tmp_path, app_dir, monkeypatch, harness="claude"):
    shutil.copytree(SAMPLE, tmp_path, dirs_exist_ok=True)
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("PYTHONPATH", str(REPO_ROOT))
    for name in [name for name in os.environ if name.startswith("COV_CORE")]:
        monkeypatch.delenv(name)
    monkeypatch.delenv(scope.VARIABLE, raising=False)
    write((OVERVIEW, SYNC, FACTORY))
    return make_agent(tmp_path, tmp_path, app_dir, monkeypatch, harness=harness)


def edit(path=PASSING, old=OLD_TEXT, new=NEW_TEXT, **extra):
    given = {"file_path": path, "old_string": old, "new_string": new}
    return {"tool": "Edit", "input": given, "apply": True, **extra}


async def choose(client, draft, tab=TAB):
    return await client.post("/api/agent/scope", json={"tab": tab, "draft": draft})


async def roll_back(client, tab=TAB):
    return await client.post("/api/agent/rollback", json={"tab": tab})


def gates(events):
    return [(event["trigger"], event["call"]) for event in events if event["kind"] == "gate"]


def calls(events, tool):
    return [
        event["call"] for event in events if event["kind"] == "command" and event["tool"] == tool
    ]


async def collect(stream, done):
    found = []
    while not done(found):
        found.append(await stream.next())
    return found


def seen(*wanted):
    def done(found):
        kinds = [event["kind"] for event in found]
        return all(kinds.count(kind) >= count for kind, count in wanted)

    return done
