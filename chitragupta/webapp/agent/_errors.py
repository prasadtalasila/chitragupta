"""The error events every adapter yields."""


def error(message: str, *, fatal: bool = False) -> dict:
    return {"kind": "error", "seq": 0, "agent": None, "message": message, "fatal": fatal}


def exited(title: str, code: int | None, said: bytes | str) -> dict:
    if isinstance(said, bytes):
        said = said.decode("utf-8", "replace").strip()
    return error(
        f"{title} exited unexpectedly (exit code {code})."
        + (f" It said: {said}" if said else "")
        + " The next prompt resumes the conversation."
    )
