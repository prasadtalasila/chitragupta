let resting: string | null = null;
let moved = false;
let last = "";
let kind = "";

// Rounded: Firefox and Chrome give some events fractions of a pixel and others none.
const placeOf = ({ screenX, screenY }: MouseEvent): string => `${Math.floor(screenX)},${Math.floor(screenY)}`;

// On a move a browser sends pointerover, then pointermove, both at the new place.
function follow(event: PointerEvent): void {
  kind = event.pointerType;
  // A finger never rests, and where it was is not where the mouse is.
  if (kind === "touch") return void (moved = true);
  const now = placeOf(event);
  if (now !== resting) moved = resting !== null;
  else if (event.type === "pointerover" || last !== "pointerover") moved = false;
  resting = now;
  last = event.type;
}
for (const type of ["pointerover", "pointermove", "pointerdown"] as const) document.addEventListener(type, follow, { capture: true, passive: true });

// Whether the pointer event being handled came of a moved pointer: a scroll or a reflow also sends one for whatever it
// brings under a pointer at rest.
export const pointerMoved = (): boolean => moved;

// Whether a mouse event only tells again of a mouse at rest, as a browser does once the page moves under it. After a tap
// its mouseleave comes before any pointer event says that it is the mouse's.
export const mouseRests = (event: MouseEvent): boolean => placeOf(event) === resting && (kind === "touch" || !moved);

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
