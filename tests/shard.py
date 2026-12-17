import os

VARIABLE = "CHITRAGUPTA_TEST_SHARD"


def parse(spec: str) -> tuple[int, int]:
    index, _, count = spec.partition("/")
    if not (index.isdigit() and count.isdigit()) or not 1 <= int(index) <= int(count):
        raise ValueError(f"{VARIABLE} must read INDEX/COUNT with 1 <= INDEX <= COUNT, not {spec!r}")
    return int(index), int(count)


def split(items: list, spec: str) -> tuple[list, list]:
    index, count = parse(spec)
    ordered = sorted(items, key=lambda item: item.nodeid)
    chosen = {item.nodeid for item in ordered[index - 1 :: count]}
    kept = [item for item in items if item.nodeid in chosen]
    return kept, [item for item in items if item.nodeid not in chosen]


def pytest_collection_modifyitems(config, items):
    spec = os.environ.pop(VARIABLE, None)
    if spec:
        kept, dropped = split(items, spec)
        config.hook.pytest_deselected(items=dropped)
        items[:] = kept
