import { ref } from "vue";

import type { Base } from "./tracked";

// `base`: the text on disk and how `text` came from it, while that is known.
export interface Buffer {
  text: string;
  expect: string;
  base?: Base | null;
}

export function holdUnsaved(event: BeforeUnloadEvent): void {
  event.preventDefault();
}

// Raised with each change to what is kept, so a page that marks it as unsaved looks again.
export const changes = ref(0);

// While any buffer is held the page asks before it unloads, and only then: a reload would lose the text.
class Buffers extends Map<string, Buffer> {
  override set(key: string, value: Buffer): this {
    super.set(key, value);
    changes.value += 1;
    window.addEventListener("beforeunload", holdUnsaved);
    return this;
  }

  override delete(key: string): boolean {
    const found = super.delete(key);
    if (found) changes.value += 1;
    if (this.size === 0) window.removeEventListener("beforeunload", holdUnsaved);
    return found;
  }

  override clear(): void {
    super.clear();
    window.removeEventListener("beforeunload", holdUnsaved);
  }
}

// Unsaved text kept when an editor is taken down, as by a change of tier, and given back when it opens again.
export const buffers = new Buffers();

export function bufferKey(draft: string, name?: string | null): string {
  return `${draft}\n${name ?? ""}`;
}
