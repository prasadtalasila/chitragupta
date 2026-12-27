// How long after a press, and how near to it in pixels, another counts as part of the same one.
const SOON = 500;
export const NEAR = 24;
// How long after a press did its work the rest of it can still come. A click later than that is one of its own: an
// assistive tool may make one with no press before it.
const REST = 1000;

// A press that opened or closed the popup must not also act on what it brought under the pointer: its made-up click
// after a touch and its second press are swallowed. Not every browser counts taps in `detail`.
export function usePresses() {
  let start = { x: 0, y: 0, at: -Infinity };
  let did: "opened" | "closed" | null = null;
  let again = false;
  let last = -Infinity;

  function act(now: "opened" | "closed"): void {
    did = now;
    last = performance.now();
  }

  function swallow(event: MouseEvent | TouchEvent): void {
    // A click with no count came from the keyboard.
    const keyed = event.type === "click" && event.detail === 0;
    if (keyed) again = false;
    if (did === null || keyed) return;
    if (performance.now() - last > REST) {
      did = null;
      return;
    }
    last = performance.now();
    event.stopPropagation();
    event.preventDefault();
  }

  function starts(event: PointerEvent): void {
    const at = performance.now();
    again = at - start.at < SOON && Math.hypot(event.clientX - start.x, event.clientY - start.y) < NEAR;
    if (!again) {
      did = null;
      start = { x: event.clientX, y: event.clientY, at };
      // Counted from its first press while the popup is open, so a run of quick presses still closes it.
    } else if (did === "closed") start.at = at;
    last = at;
  }

  return {
    // `starts` lets the press through, for a handle that a drag may follow.
    starts,
    began(event: PointerEvent): void {
      starts(event);
      swallow(event);
    },
    swallow,
    repeated: () => again,
    opened: () => act("opened"),
    closed: () => act("closed"),
    // What is shown changed, which a press that is closing the popup may have done on its way.
    turned: () => act(did ?? "opened"),
    // Closed by a key: the next press is its own, wherever it lands.
    over(): void {
      did = null;
      start.at = -Infinity;
    },
  };
}
