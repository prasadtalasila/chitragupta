import { defineStore } from "pinia";

import { loadProblem } from "@/api/problems";
import { consoleText, shellCommand } from "@/console/text";

import { useLayoutStore } from "./layout";

export const OFFLINE = "The server is not answering.";

export interface ConsoleEntry {
  id: number;
  // What a terminal would run, drawn after a `$`; null for a refusal or the webapp's own act.
  command: string | null;
  // The line drawn in place of a command: the refused route's verb, or "webapp: …".
  title: string | null;
  text: string;
  failed: boolean;
  time: number;
  running: boolean;
  // Said once, as the last line of a job's entry, when it ends.
  ended: string | null;
}

type Payload = Record<string, unknown>;

// The session's runs, newest last; never persisted. A run with nowhere else to answer opens the console; one whose
// result shows elsewhere (`open` false), and every run on the narrow tier, marks the fold bar unread instead.
export const useConsoleStore = defineStore("console", {
  state: () => ({ entries: [] as ConsoleEntry[], next: 1, unread: false, revealed: null as number | null }),
  getters: {
    last: (state): ConsoleEntry | null => state.entries.at(-1) ?? null,
  },
  actions: {
    add(fields: Pick<ConsoleEntry, "command" | "title" | "text" | "failed"> & { running?: boolean }, open = true): number {
      const id = this.next++;
      this.entries.push({ running: false, ended: null, ...fields, id, time: Date.now() });
      const layout = useLayoutStore();
      if (open && layout.tier !== "narrow") layout.setConsoleOpen(true, false);
      else if (!layout.consoleShown) this.unread = true;
      return id;
    },
    payload(answer: object, open = true, text?: string): number {
      const payload = answer as Payload;
      const command = typeof payload.command === "string" ? shellCommand(payload.command) : null;
      return this.add({ command, title: command === null ? String(payload.verb ?? "") : null, text: text ?? consoleText(payload), failed: false }, open);
    },
    refused(verb: string, error: unknown, open = true): number {
      return this.add({ command: null, title: verb, text: loadProblem(error, "list") ?? OFFLINE, failed: true }, open);
    },
    // The webapp's own acts answer in the Agent pane, a toast or a banner.
    webapp(what: string, text = "", failed = false): number {
      return this.add({ command: null, title: `webapp: ${what}`, text, failed }, false);
    },
    update(id: number, fields: Partial<Pick<ConsoleEntry, "command" | "text" | "failed" | "running" | "ended">>): void {
      const entry = this.entries.find((found) => found.id === id);
      if (entry) Object.assign(entry, fields);
    },
    // Opens the console at an entry, for a result shown elsewhere; the pane goes to it and forgets the asking.
    reveal(id: number): void {
      useLayoutStore().setConsoleOpen(true, false);
      this.revealed = id;
    },
    clear(): void {
      this.entries = [];
    },
    copy(): string {
      return this.entries.map((entry) => [entry.command === null ? entry.title : `$ ${entry.command}`, entry.text].filter(Boolean).join("\n")).join("\n\n");
    },
  },
});

// A person's run: its payload, or its refusal, goes to the console, and the caller gets the answer unchanged.
// `brief`: one line in place of the whole payload, for a read whose rows the screen already shows.
export async function logged<T extends object>(verb: string, run: Promise<T>, { open = true, brief }: { open?: boolean; brief?: (answer: T) => string } = {}): Promise<T> {
  try {
    const answer = await run;
    useConsoleStore().payload(answer, open, brief?.(answer));
    return answer;
  } catch (error) {
    useConsoleStore().refused(verb, error, open);
    throw error;
  }
}
