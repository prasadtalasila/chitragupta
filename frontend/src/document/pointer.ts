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
