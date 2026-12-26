// How long after a press, and how near to it in pixels, another counts as the rest of the same double-click or tap.
const SOON = 500;
const NEAR = 24;

// A press that opened or closed the popup must not also act on what it brought under the pointer: its made-up click
// after a touch and its second press are swallowed. Not every browser counts taps in `detail`.
export function usePresses() {
  let start = { x: 0, y: 0, at: -Infinity };
  let did: "opened" | "closed" | null = null;
  let again = false;

  function swallow(event: MouseEvent | TouchEvent): void {
    // A click with no count came from the keyboard.
    const keyed = event.type === "click" && event.detail === 0;
    if (keyed) again = false;
    if (did === null || keyed) return;
    event.stopPropagation();
    event.preventDefault();
  }

  return {
    began(event: PointerEvent): void {
      const at = performance.now();
      again = at - start.at < SOON && Math.hypot(event.clientX - start.x, event.clientY - start.y) < NEAR;
      if (!again) {
        did = null;
        start = { x: event.clientX, y: event.clientY, at };
        // Counted from its first press while the popup is open, so a run of quick presses still closes it.
      } else if (did === "closed") start.at = at;
      swallow(event);
    },
    swallow,
    // The press being handled is the rest of the one before it.
    repeated: () => again,
    opened: () => void (did = "opened"),
    closed: () => void (did = "closed"),
    // What is shown changed, which a press that is closing the popup may have done on its way.
    turned: () => void (did ??= "opened"),
    // Closed by a key: the next press is its own, wherever it lands.
    over(): void {
      did = null;
      start.at = -Infinity;
    },
  };
}
