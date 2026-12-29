"""What one checked figure amounts to. Derived checks are properties so a `FigureResult` cannot hold
boxes that disagree with its findings.
"""

from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.tikz._drawn import Drawn
from chitragupta.core.tikz._geometry import (
    Box,
    emptiness,
    overlaps,
    panels_emptiness,
    protrudes,
)

EMPTINESS_LABEL = "advisory, human-read only -- nothing consumes this"


@dataclass
class FigureResult:
    """`boxes` is `None` where no geometry was obtained: `skipped` means the host cannot compile any
    figure, `failed` that this one is broken.
    """

    path: Path
    overlong: list[tuple[str, int]] = field(default_factory=list)
    edges: list[tuple[str, str]] = field(default_factory=list)
    stranded: list[str] = field(default_factory=list)
    by_hand: list[str] = field(default_factory=list)
    declared: list[str] = field(default_factory=list)
    boxes: dict[str, Box] | None = None
    skipped: str = ""
    failed: str | None = None
    # From `figure check`'s boxed probe only.
    input_width: float | None = None
    drawn: Drawn | None = None
    # Each picture's boxes where there are several, each in its own frame; `boxes` merges them.
    panels: list[dict[str, Box]] = field(default_factory=list)

    @property
    def overlapping(self) -> list[tuple[str, str]]:
        if self.panels:
            return [pair for panel in self.panels for pair in overlaps(panel)]
        return overlaps(self.boxes) if self.boxes else []

    @property
    def unmeasured(self) -> list[str]:
        """Declared names the geometry did not come back with, so a protrusion beside them is not to
        be trusted. Empty when nothing was attempted (`boxes is None`).
        """
        if self.boxes is None:
            return []
        return [name for name in self.declared if name not in self.boxes]

    @property
    def nothing_measurable(self) -> bool:
        """Every check needs a named node, so a figure naming none would look clean because nothing
        ran (#405).
        """
        if self.boxes is None:
            return False
        return not any(name in self.boxes for name in self.declared)

    @property
    def protruding(self) -> bool:
        if self.panels:
            return any(protrudes(panel) for panel in self.panels)
        return protrudes(self.boxes) if self.boxes else False

    @property
    def empty_fraction(self) -> float | None:
        if self.panels:
            return panels_emptiness(self.panels)
        return emptiness(self.boxes) if self.boxes else None

    @property
    def has_findings(self) -> bool:
        """Excludes `empty_fraction` and `unmeasured`: counting either is the first step to
        optimising it.
        """
        return bool(
            self.overlong
            or self.overlapping
            or self.protruding
            or self.stranded
            or self.by_hand
            or self.nothing_measurable
            or self.failed
        )
