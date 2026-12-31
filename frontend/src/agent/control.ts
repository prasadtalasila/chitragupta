import { markRaw } from "vue";

import type { StreamControl } from "@/lib/stream";

// How long a page waits for the first session before it draws itself without one.
export const PATIENCE_MS = 2500;

export interface Control extends StreamControl {
  patience: ReturnType<typeof setTimeout> | null;
}

export function newControl(): Control {
  return markRaw({ controller: null, timer: null, attempt: 0, patience: null });
}
