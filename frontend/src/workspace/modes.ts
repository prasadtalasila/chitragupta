export type Mode = "read" | "edit" | "split";

export const MODES: readonly Mode[] = ["read", "edit", "split"];

export const NEEDS_WIDTH = "Needs more width";

export function modeOf(asked: unknown): Mode {
  return MODES.find((mode) => mode === asked) ?? "read";
}

// The old screen's stage ids, as links still name them, and the steps they became.
export const OLD_STEPS: Readonly<Record<string, string>> = {
  scope: "scope",
  evidence: "retrieval",
  outline: "outline",
  draft: "content",
  check: "report",
  output: "render",
};

// Until the step menu lands, the rail draws the steps payload's stages: each step's stage.
export const STAGE_OF: Readonly<Record<string, string>> = Object.fromEntries(Object.entries(OLD_STEPS).map(([stage, id]) => [id, stage]));

export const LAST_DRAFT_KEY = "chitragupta.lastDraft";
