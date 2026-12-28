import { type Choice, NO_CHOICE } from "@/agent/modelChoice";
import { readItem, removeItem, storageOf, writeItem } from "@/lib/storage";

export const TAB_KEY = "chitragupta.agent.tab";
export const SESSION_KEY = "chitragupta.agent.session";
export const CHOICE_KEY = "chitragupta.agent.choice";
// Written when this tab's agent takes or lets go of a draft, so the browser's other tabs ask the server again.
export const HOLD_KEY = "chitragupta.hold";

// The server's rule for a tab key.
const TAB = /^[A-Za-z0-9-]{1,64}$/;

function tabStorage(win: Window): Storage | null {
  return storageOf(win, "sessionStorage");
}

export function newTab(win: Window): string {
  const tab = win.crypto.randomUUID();
  writeItem(tabStorage(win), TAB_KEY, tab);
  return tab;
}

// Per browser tab: sessionStorage outlives a reload, and the server keeps one stream per key.
export function tabOf(win: Window): string {
  const saved = readItem(tabStorage(win), TAB_KEY);
  return saved !== null && TAB.test(saved) ? saved : newTab(win);
}

export function savedSession(win: Window): string | null {
  return readItem(tabStorage(win), SESSION_KEY);
}

export function saveSession(win: Window, id: string): void {
  writeItem(tabStorage(win), SESSION_KEY, id);
}

export function sayHold(win: Window): void {
  writeItem(storageOf(win, "localStorage"), HOLD_KEY, String(Date.now()));
}

export function forgetSession(win: Window): void {
  removeItem(tabStorage(win), SESSION_KEY);
}

function textOf(value: unknown): string | null {
  return typeof value === "string" && value ? value : null;
}

export function savedChoice(win: Window): Choice {
  try {
    const saved = JSON.parse(readItem(tabStorage(win), CHOICE_KEY) ?? "null");
    const model = textOf(saved?.model);
    return { model, effort: model && textOf(saved?.effort) };
  } catch {
    return { ...NO_CHOICE };
  }
}

export function saveChoice(win: Window, choice: Choice): void {
  writeItem(tabStorage(win), CHOICE_KEY, JSON.stringify(choice));
}
