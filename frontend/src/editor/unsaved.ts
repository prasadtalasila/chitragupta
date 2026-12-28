import { watch } from "vue";

import { bufferKey, buffers, changes } from "./buffers";

interface OpenEditor {
  unsaved(): boolean;
  // What the save was refused with, in the server's words; null once the text is on disk.
  save(): Promise<string | null>;
}

export const openEditors = new Map<string, OpenEditor>();

const NAMES = [null, "scope.md", "outline.md", "sections.md", "steering.md"] as const;

// The draft's text and its dossier's files with words not on disk, in an open editor or kept from one; null is the draft.
export function unsavedFiles(draft: string): (string | null)[] {
  return NAMES.filter((name) => {
    const key = bufferKey(draft, name);
    return openEditors.get(key)?.unsaved() || buffers.has(key);
  });
}

// `told` once what is kept changes: an editor was taken down or opened, or its text was saved from elsewhere. At once,
// so an editor that opens with its kept text has the last word.
export function onKept(told: () => void): void {
  watch(changes, told, { flush: "sync" });
}
