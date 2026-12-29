import json


def drafts_project(tmp_path):
    found = tmp_path / "project"
    (found / "content" / "drafts").mkdir(parents=True)
    return found


def jsonl_lines(state, name):
    path = state / name
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
