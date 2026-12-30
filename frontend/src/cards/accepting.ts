import { writeProblem } from "@/api/problems";
import { acceptSources, unacceptSources } from "@/api/sources";
import { useConsoleStore } from "@/stores/console";

// How long the message with its Undo stays.
export const SHOWN = 5000;

// `ids`: what its Undo takes back.
export interface Accepted {
  line: number;
  ids: readonly string[];
}

interface AnswerRecord {
  verb: string;
  accept(draft: string, ids: readonly string[]): Promise<object>;
  unaccept(draft: string, ids: readonly string[]): Promise<object>;
}
const AGENDA: AnswerRecord = { verb: "review agenda", accept: (draft, ids) => acceptSources(draft, ids), unaccept: (draft, ids) => unacceptSources(draft, ids) };

interface Accepting<A> {
  draft: string;
  state: { busy: boolean; trouble: string | null; accepted: A | null };
  // The cards read again after each write. Uncited's may re-file a report that is not current, since its Accept waits for
  // one that is; Sources' starts no re-check, since its Accept needs none.
  reread(): Promise<void>;
  // Where the type keeps an answer, when that is not the agenda's record.
  record?: AnswerRecord;
  // The type's own words for a refusal, or null for the core's.
  refused?(error: unknown): string | null;
}

// Accepting a card into the agenda's record, and taking that back.
export function useAccepting<A extends Accepted>({ draft, state, reread, refused, record = AGENDA }: Accepting<A>) {
  let timer: ReturnType<typeof setTimeout> | undefined;
  // The message that a card was accepted waits for the read that takes the card away.
  let awaiting = false;

  async function write(send: () => Promise<object>): Promise<boolean> {
    state.busy = true;
    state.trouble = null;
    try {
      useConsoleStore().payload(await send(), false);
      return true;
    } catch (error) {
      useConsoleStore().refused(record.verb, error, false);
      state.trouble = refused?.(error) ?? writeProblem(error);
      return false;
    } finally {
      state.busy = false;
    }
  }

  function hold(): void {
    awaiting = false;
    clearTimeout(timer);
    timer = setTimeout(() => (state.accepted = null), SHOWN);
  }

  // Told by the cards' last read once it has answered, so Undo has its full time after the card has gone.
  function settled(): void {
    if (awaiting) hold();
  }

  async function accept(ids: readonly string[], accepted: A): Promise<void> {
    if (!(await write(() => record.accept(draft, ids)))) return;
    clearTimeout(timer);
    state.accepted = accepted;
    awaiting = true;
    await reread();
  }

  async function unaccept(ids: readonly string[]): Promise<void> {
    if (!(await write(() => record.unaccept(draft, ids)))) return;
    if (state.accepted?.ids.every((id) => ids.includes(id))) state.accepted = null;
    await reread();
  }

  async function undo(): Promise<void> {
    clearTimeout(timer);
    await unaccept(state.accepted!.ids);
    if (state.accepted) hold();
  }

  return { accept, unaccept, undo, settled, stop: () => clearTimeout(timer) };
}
