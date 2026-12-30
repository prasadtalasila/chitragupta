from contextlib import contextmanager

import pytest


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
