import type { StepStage, StepTask } from "@/api/generated/draft/dossier/status";

export interface Mark {
  icon: string;
  words: string;
  // The tick says done on its own; the words stay for a screen reader.
  quiet?: true;
}

// A state is said in words beside its icon, never by colour alone.
export const TASK_MARKS: Readonly<Record<StepTask["state"], Mark>> = {
  done: { icon: "✓", words: "done", quiet: true },
  pending: { icon: "○", words: "pending" },
  not_used: { icon: "–", words: "not used" },
  unrecorded: { icon: "◌", words: "not recorded by any file" },
  unknown: { icon: "?", words: "unknown" },
};

export const STAGE_MARKS: Readonly<Record<StepStage["state"], Mark>> = {
  done: { icon: "✓", words: "done", quiet: true },
  current: { icon: "▸", words: "current" },
  pending: { icon: "○", words: "pending" },
  not_used: { icon: "–", words: "not used" },
};

export const STALE_MARK: Mark = { icon: "!", words: "out of date" };

export const FILLED_MARK: Mark = { icon: "◐", words: "filled in, not run yet" };

export function stageMark(stage: Pick<StepStage, "state" | "filled">): Mark {
  return stage.filled && stage.state !== "done" ? FILLED_MARK : STAGE_MARKS[stage.state];
}
