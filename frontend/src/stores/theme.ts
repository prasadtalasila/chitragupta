import { defineStore } from "pinia";

import { readItem, storageOf, writeItem } from "@/lib/storage";

export type Mode = "light" | "dark" | "system";

export const THEME_KEY = "chitragupta.theme";

const NEXT: Readonly<Record<Mode, Mode>> = { light: "dark", dark: "system", system: "light" };

export function savedMode(win: Window): Mode {
  const saved = readItem(storageOf(win, "localStorage"), THEME_KEY);
  return saved !== null && Object.hasOwn(NEXT, saved) ? (saved as Mode) : "system";
}

// An attribute, never a style: style-src 'self' refuses an inline style.
export function applyMode(doc: Document, mode: Mode): void {
  doc.documentElement.dataset.theme = mode;
}

export const useThemeStore = defineStore("theme", {
  state: () => ({ mode: savedMode(window) }),
  actions: {
    cycle(): void {
      this.mode = NEXT[this.mode];
      writeItem(storageOf(window, "localStorage"), THEME_KEY, this.mode);
      applyMode(document, this.mode);
    },
  },
});
