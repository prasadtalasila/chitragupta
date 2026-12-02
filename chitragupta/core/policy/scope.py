"""What the agent may currently change: `read`, or one draft."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Scope:
    # POSIX, relative to the project root, under `content/drafts/`.
    draft: str | None = None


READ = Scope()
