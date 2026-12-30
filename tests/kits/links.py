import os

import pytest


def linked(link, target):
    try:
        os.symlink(target, link)
    except OSError:
        pytest.skip("no symlinks here")
