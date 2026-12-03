export const DELAY = 250;

export type Outcome<T> = { ok: true; value: T } | { ok: false; error: unknown };

export interface Schedule {
  type(query: string): void;
  cancel(): void;
}

// One request in flight per tab: an aborted fetch does not stop the core call, so a tab must never queue more than
// one on the single executor. A result is delivered only while its query is still the box's text.
export function schedule<T>(
  run: (query: string) => Promise<T>,
  deliver: (query: string, outcome: Outcome<T>) => void,
  current: () => string,
  delay = DELAY,
): Schedule {
  let timer: ReturnType<typeof setTimeout> | undefined;
  let running = false;
  let waiting: string | null = null;

  async function start(query: string): Promise<void> {
    running = true;
    let outcome: Outcome<T>;
    try {
      outcome = { ok: true, value: await run(query) };
    } catch (error) {
      outcome = { ok: false, error };
    }
    running = false;
    if (current() === query) deliver(query, outcome);
    const next = waiting;
    waiting = null;
    // The same query again is the answer just given, or one the box no longer holds and its own timer replaces.
    if (next !== null && next !== query) void start(next);
  }

  return {
    type(query) {
      clearTimeout(timer);
      timer = setTimeout(() => {
        if (running) waiting = query;
        else void start(query);
      }, delay);
    },
    cancel() {
      clearTimeout(timer);
      waiting = null;
    },
  };
}
