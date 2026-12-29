import asyncio
import json

WAIT = 20


def drafts_project(tmp_path):
    found = tmp_path / "project"
    (found / "content" / "drafts").mkdir(parents=True)
    return found


def jsonl_lines(state, name):
    path = state / name
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


async def until(stream, done):
    found = []
    while True:
        item = await asyncio.wait_for(anext(stream), WAIT)
        found.append(item)
        if done(item):
            return found


async def models_of(adapter):
    await adapter.start()
    found = await adapter.models()
    await adapter.stop()
    return found
