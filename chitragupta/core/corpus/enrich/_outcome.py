"""What a stage returns: `run.py` reads `status` and prints `detail`."""


def ran(**detail: object) -> dict:
    return {"status": "ok", "detail": detail}


def skipped(reason: str) -> dict:
    return {"status": "skipped", "detail": {"reason": reason}}
