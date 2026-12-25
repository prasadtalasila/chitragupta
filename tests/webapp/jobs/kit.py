import asyncio
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from tests.conftest import REPO_ROOT

WAIT = 30
FAKE = ("-P", "-m", "tests.fake_pipeline")


def argv(directory, steps, *, lock=True):
    script = directory / f"script-{len(list(directory.glob('script-*')))}.json"
    script.write_text(json.dumps({"lock": lock, "steps": steps}), encoding="utf-8")
    return [sys.executable, *FAKE, str(script)]


def project(root):
    root.mkdir(parents=True, exist_ok=True)
    shutil.copy(REPO_ROOT / "config.toml.example", root / "config.toml")
    return root


def parse(data):
    fields = {}
    for line in data.decode("utf-8").splitlines():
        if line.startswith(":") or not line:
            continue
        name, _, value = line.partition(": ")
        fields[name] = value
    if not fields:
        return {"comment": data.decode("utf-8")}
    found = {"event": fields["event"], "data": json.loads(fields["data"])}
    found["id"] = int(fields["id"]) if "id" in fields else None
    return found


async def drained(reader):
    found = []
    while (data := await asyncio.wait_for(reader.get(), WAIT)) is not None:
        found.append(parse(data))
    return found


async def until(reader, predicate):
    found = []
    while True:
        data = await asyncio.wait_for(reader.get(), WAIT)
        assert data is not None, found
        found.append(parse(data))
        if predicate(found[-1]):
            return found


async def under_way(*jobs):
    async def seen():
        while any(job.last_id < 2 for job in jobs):
            await asyncio.sleep(0.02)

    await asyncio.wait_for(seen(), WAIT)
    assert [job.outcome for job in jobs] == [None] * len(jobs)


def kinds(found):
    return [each["event"] for each in found]


def alive(pid):
    if sys.platform == "win32":
        listed = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, check=False
        )
        return str(pid) in listed.stdout
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    stat = Path(f"/proc/{pid}/stat")
    return not stat.exists() or stat.read_text(encoding="utf-8").rsplit(")", 1)[1].split()[0] != "Z"


async def gone(pid):
    async with asyncio.timeout(WAIT):
        while alive(pid):
            await asyncio.sleep(0.02)


def pids(folder):
    return [int(each.name) for each in folder.iterdir()]


def run(coro):
    return asyncio.run(asyncio.wait_for(coro, WAIT * 2))
