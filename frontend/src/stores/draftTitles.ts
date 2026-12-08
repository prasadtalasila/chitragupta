import { defineStore } from "pinia";

import { listDrafts } from "@/api/drafts";
import type { DossierEntry } from "@/api/generated/draft/dossier/list";

// A draft the list does not hold, or holds untitled, is named by its file.
export function fileOf(draft: string): string {
  return draft.slice(draft.lastIndexOf("/") + 1);
}

export const useDraftTitlesStore = defineStore("draftTitles", {
  state: () => ({ titles: {} as Record<string, string>, asked: false }),
  getters: {
    titleOf: (state) => (draft: string): string => state.titles[draft] ?? fileOf(draft),
  },
  actions: {
    async load(): Promise<void> {
      if (this.asked) return;
      this.asked = true;
      try {
        this.remember((await listDrafts()).dossiers);
      } catch {
        this.asked = false;
      }
    },
    // Every list of the drafts a screen fetches for itself names them here too.
    remember(dossiers: readonly DossierEntry[]): void {
      this.asked = true;
      this.titles = Object.fromEntries(dossiers.flatMap((entry) => (entry.draft && entry.title ? [[entry.draft, entry.title]] : [])));
    },
  },
});
