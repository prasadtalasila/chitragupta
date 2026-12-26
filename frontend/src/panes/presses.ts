// How long after a press, and how near to it in pixels, another counts as the rest of the same double-click or tap.
const SOON = 500;
const NEAR = 24;

// Tells the rest of a double press from a press of its own. Not every browser counts taps in `detail`.
export function usePresses() {
  let start = { x: 0, y: 0, at: -Infinity };
  let repeated = false;
  let over = false;

  // What opened the popup, or closed it, must not also act on what its second press lands on.
  function swallow(event: MouseEvent | TouchEvent): void {
    // A click with no count came from the keyboard.
    if (!repeated || !over || (event.type === "click" && event.detail === 0)) return;
    event.stopPropagation();
    event.preventDefault();
  }

  return {
    began(event: PointerEvent): void {
      const at = performance.now();
      repeated = at - start.at < SOON && Math.hypot(event.clientX - start.x, event.clientY - start.y) < NEAR;
      if (!repeated) {
        over = false;
        start = { x: event.clientX, y: event.clientY, at };
      } else if (over) start.at = at;
      swallow(event);
    },
    swallow,
    repeats: () => repeated,
    // The press closed the popup, so the view must not get the rest of it.
    closed(): void {
      over = true;
    },
  };
}
