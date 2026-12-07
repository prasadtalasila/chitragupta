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

// The session's runs, newest last; never persisted. Every entry is one a person started, so each opens the console.
export const useConsoleStore = defineStore("console", {
  state: () => ({ entries: [] as ConsoleEntry[], next: 1 }),
  getters: {
    last: (state): ConsoleEntry | null => state.entries.at(-1) ?? null,
  },
  actions: {
    add(fields: Pick<ConsoleEntry, "command" | "title" | "text" | "failed"> & { running?: boolean }): number {
      const id = this.next++;
      this.entries.push({ running: false, ended: null, ...fields, id, time: Date.now() });
      useLayoutStore().setConsoleOpen(true);
      return id;
    },
    payload(answer: object): number {
      const payload = answer as Payload;
      const command = typeof payload.command === "string" ? shellCommand(payload.command) : null;
      return this.add({ command, title: command === null ? String(payload.verb ?? "") : null, text: consoleText(payload), failed: false });
    },
    refused(verb: string, error: unknown): number {
      return this.add({ command: null, title: verb, text: loadProblem(error, "list") ?? OFFLINE, failed: true });
    },
    webapp(what: string, text = "", failed = false): number {
      return this.add({ command: null, title: `webapp: ${what}`, text, failed });
    },
    update(id: number, fields: Partial<Pick<ConsoleEntry, "command" | "text" | "failed" | "running" | "ended">>): void {
      const entry = this.entries.find((found) => found.id === id);
      if (entry) Object.assign(entry, fields);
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
export async function logged<T extends object>(verb: string, run: Promise<T>): Promise<T> {
  try {
    const answer = await run;
    useConsoleStore().payload(answer);
    return answer;
  } catch (error) {
    useConsoleStore().refused(verb, error);
    throw error;
  }
}
