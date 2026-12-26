let resting: string | null = null;
let moved = false;
let last = "";

// On a move a browser sends pointerover, then pointermove, both at the new place. Rounded: Firefox and Chrome give some
// events fractions of a pixel and others none.
function follow({ type, screenX, screenY }: PointerEvent): void {
  const now = `${Math.floor(screenX)},${Math.floor(screenY)}`;
  if (now !== resting) moved = resting !== null;
  else if (type === "pointerover" || last !== "pointerover") moved = false;
  resting = now;
  last = type;
}
for (const type of ["pointerover", "pointermove", "pointerdown"] as const) document.addEventListener(type, follow, { capture: true, passive: true });

// Whether the pointer event being handled came of a moved pointer: a scroll or a reflow also sends one for whatever it
// brings under a pointer at rest.
export const pointerMoved = (): boolean => moved;

const ends = (found: Selection) => [found.anchorNode, found.anchorOffset, found.focusNode, found.focusOffset];
let before: unknown[] = [];
document.addEventListener("pointerdown", () => (before = ends(document.getSelection()!)), { capture: true, passive: true });

// Whether the press that a click ends has selected text in `root`. One on a selection made before still finds it in its
// click, as Chrome lets it go only after.
export function pressSelected(root: HTMLElement): boolean {
  const now = document.getSelection()!;
  return !now.isCollapsed && root.contains(now.anchorNode) && ends(now).some((end, index) => end !== before[index]);
}
