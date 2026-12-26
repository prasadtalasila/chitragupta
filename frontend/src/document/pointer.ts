let resting: string | null = null;
let moved = false;
let last = "";
let kind = "";

// On a move a browser sends pointerover, then pointermove, both at the new place. Rounded: Firefox and Chrome give some
// events fractions of a pixel and others none.
function follow({ type, screenX, screenY, pointerType }: PointerEvent): void {
  const now = `${Math.floor(screenX)},${Math.floor(screenY)}`;
  if (now !== resting) moved = resting !== null;
  else if (type === "pointerover" || last !== "pointerover") moved = false;
  resting = now;
  last = type;
  kind = pointerType;
}
for (const type of ["pointerover", "pointermove", "pointerdown"] as const) document.addEventListener(type, follow, { capture: true, passive: true });

// Whether the pointer event being handled came of a moved pointer: a scroll or a reflow also sends one for whatever it
// brings under a pointer at rest.
export const pointerMoved = (): boolean => moved;

// Whether a finger made the mouse event being handled: a browser sends one after a tap, which does not say so.
export const fromTouch = (): boolean => kind === "touch";

const ends = (found: Selection) => [found.anchorNode, found.anchorOffset, found.focusNode, found.focusOffset];
let before: unknown[] = [];
document.addEventListener("pointerdown", () => (before = ends(document.getSelection()!)), { capture: true, passive: true });

// The ends are compared as Chrome still reports an older selection during a click made on it.
export function pressSelected(root: HTMLElement): boolean {
  const now = document.getSelection()!;
  return !now.isCollapsed && root.contains(now.anchorNode) && ends(now).some((end, index) => end !== before[index]);
}
