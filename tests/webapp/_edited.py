from contextlib import contextmanager

import pytest

RAWS = {
    "lf": b"# T\n\nOne.\n",
    "crlf": b"# T\r\n\r\nOne.\r\n",
    "mixed": b"# T\r\n\nOne.\r",
    "bom": b"\xef\xbb\xbf# T\r\n\r\nCaf\xc3\xa9.\r\n",
}


@contextmanager
def edited_after(module, name, path, data):
    real = getattr(module, name)

    def then_edit(*args, **named):
        found = real(*args, **named)
        path.write_bytes(data)
        return found

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(module, name, then_edit)
        yield


@contextmanager
def edited_before(module, name, path, data):
    real = getattr(module, name)

    def edit_first(*args, **named):
        path.write_bytes(data)
        return real(*args, **named)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(module, name, edit_first)
        yield
