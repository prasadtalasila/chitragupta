export type Mode = "read" | "edit" | "split";

export const MODES: readonly Mode[] = ["read", "edit", "split"];

export const NEEDS_WIDTH = "Needs more width";

export function modeOf(asked: unknown): Mode {
  return MODES.find((mode) => mode === asked) ?? "read";
}

export const LAST_DRAFT_KEY = "chitragupta.lastDraft";
