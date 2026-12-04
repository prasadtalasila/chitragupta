import { reactive, ref } from "vue";

import { loadProblem } from "@/api/problems";

import type { ActionId } from "./actions";
import type { Result, Shown } from "./lines";

const OFFLINE = "The server is not answering.";

// One read per action at a time: a second click waits on the first, whose result opens the sheet.
export function useReads() {
  const open = ref(false);
  const result = ref<Result | null>(null);
  const busy = reactive<Partial<Record<ActionId, boolean>>>({});
  const flights = new Map<ActionId, Promise<void>>();

  async function run(id: ActionId, title: string, fetch: () => Promise<Shown>): Promise<void> {
    busy[id] = true;
    try {
      result.value = { title, ...(await fetch()), problem: null };
    } catch (error) {
      result.value = { title, lines: [], problem: loadProblem(error, "list") ?? OFFLINE };
    } finally {
      busy[id] = false;
    }
    open.value = true;
  }

  // A write is single-flight the same way: the page asks no confirmation for a regenerable output.
  function write(id: ActionId, title: string, fetch: () => Promise<Shown>): Promise<void> {
    if (!flights.has(id)) flights.set(id, run(id, title, fetch).finally(() => flights.delete(id)));
    return flights.get(id)!;
  }

  function read(id: ActionId, title: string, fetch: () => Promise<readonly string[]>): Promise<void> {
    return write(id, title, async () => ({ lines: await fetch(), files: [] }));
  }

  return { open, result, busy, read, write };
}
