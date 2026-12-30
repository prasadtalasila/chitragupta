"""How every rule cuts a line into words. Three cuts, each for the rules named at it: read alike,
some line a rule refuses today would pass.
"""

import re

# For the terminal rule. A word keeps its backtick, which that rule cannot expand and so refuses,
# and its `=`, which it splits itself.
WHOLE_WORDS = re.compile(r"[\s;&|()<>]+")
# For the globs and the Codex home. A word keeps its `=`, as the shell reads `x=*`: no glob.
SHELL_WORDS = re.compile(r"[\s;&|()<>`]+")
# For the rules that refuse a private name wherever it stands: quoted, or after a `=`.
PATH_WORDS = re.compile(r"[\s;&|()<>`'\"=]+")
# The same, cut at each part of a path and at a variable.
PATH_SEGMENTS = re.compile(r"[\s/\\'\"=;&|()<>`:$]+")

# What makes a word a glob for the rules that look on disk or for a name. The terminal rules hold
# sets of their own: `terminal.py` all that could spell `chitragupta`, and `terminal_paths.py` a `]`
# too, with a brace as a word it cannot expand.
OPENS_GLOB = frozenset("*?[{")
