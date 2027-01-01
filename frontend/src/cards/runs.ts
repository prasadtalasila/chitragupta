import { Refusal } from "@/api/client";

export const POLL = 3000;
const POLLS = 1200;
// A command asked again this many times while one runs elsewhere, about ten minutes.
export const TRIES = 200;
// The server dropped this request because the same one is still running: it is running, not failed.
export const busy = (error: unknown) => error instanceof Refusal && error.refusal?.reason === "busy";
// Every slot was taken by other commands: this one never ran, and may be sent again.
export const full = (error: unknown) => error instanceof Refusal && error.refusal?.reason === "queue_full";
// A person stopped it: nothing failed, and nothing changed.
export const halted = (error: unknown) => error instanceof Refusal && error.refusal?.reason === "stopped";
export const later = () => new Promise((done) => setTimeout(done, POLL));

// Asked again while the same request runs elsewhere or the queue of commands is full. Null once `wanted` no
// longer holds; `waited` is what is said when it never got its turn.
export async function patiently<T>(ask: () => Promise<T>, wanted: () => boolean, waited: string): Promise<T | null> {
  for (let tries = 0; wanted(); tries++) {
    try {
      return await ask();
    } catch (error) {
      if (!busy(error) && (!full(error) || tries >= TRIES)) throw error;
      if (tries >= TRIES) throw new Refusal("conflict", "", { reason: "conflict", message: waited, exit_code: 1 });
    }
    await later();
  }
  return null;
}

// Asks again until `ended` holds: a run another page or the CLI started is ending on its own. Null when it never did.
export async function polled<T>(ask: () => Promise<T | null>, ended: (found: T) => boolean): Promise<T | null> {
  for (let polls = 0; polls < POLLS; polls++) {
    await later();
    const found = await ask().catch(() => null);
    if (found && ended(found)) return found;
  }
  return null;
}
