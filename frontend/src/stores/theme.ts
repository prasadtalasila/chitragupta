import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { readItem, storageOf, writeItem } from "@/lib/storage";

// "system" is where a browser starts, until the button is first pressed.
export type Mode = "light" | "dark" | "system";

export const THEME_KEY = "chitragupta.theme";

export function savedMode(win: Window): Mode {
  const saved = readItem(storageOf(win, "localStorage"), THEME_KEY);
  return saved === "light" || saved === "dark" ? saved : "system";
}

// An attribute, never a style: style-src 'self' refuses an inline style.
export function applyMode(doc: Document, mode: Mode): void {
  doc.documentElement.dataset.theme = mode;
}

export const useThemeStore = defineStore("theme", () => {
  const system = window.matchMedia("(prefers-color-scheme: dark)");
  const mode = ref(savedMode(window));
  const systemDark = ref(system.matches);
  const dark = computed(() => (mode.value === "system" ? systemDark.value : mode.value === "dark"));
  system.addEventListener("change", (event) => (systemDark.value = event.matches));

  function toggle(): void {
    mode.value = dark.value ? "light" : "dark";
    writeItem(storageOf(window, "localStorage"), THEME_KEY, mode.value);
    applyMode(document, mode.value);
  }

  return { mode, systemDark, dark, toggle };
});
