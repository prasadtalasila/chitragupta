import { readItem, removeItem, storageOf, writeItem } from "@/lib/storage";

export const TAB_KEY = "chitragupta.agent.tab";
export const SESSION_KEY = "chitragupta.agent.session";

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

export function forgetSession(win: Window): void {
  removeItem(tabStorage(win), SESSION_KEY);
}
