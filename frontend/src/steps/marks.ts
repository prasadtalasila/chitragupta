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

export function stageName(stage: StepStage, index: number): string {
  return `${index + 1}. ${stage.label}, ${STAGE_MARKS[stage.state].words}`;
}
