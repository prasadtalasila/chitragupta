import { markRaw } from "vue";

// How long a page waits for the first session before it draws itself without one.
export const PATIENCE_MS = 2500;

export interface Control {
  controller: AbortController | null;
  timer: ReturnType<typeof setTimeout> | null;
  attempt: number;
  patience: ReturnType<typeof setTimeout> | null;
}

export function newControl(): Control {
  return markRaw({ controller: null, timer: null, attempt: 0, patience: null });
}
