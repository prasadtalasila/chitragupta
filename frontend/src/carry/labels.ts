import type { Answer } from "@/api/carry";
import type { CarryPayload, CarryPosition } from "@/api/generated/draft/carry";

import { bufferKey, buffers } from "@/editor/buffers";

import { touched } from "./where";

export const WRITING = "The agent is still working on this draft. Wait for it to finish, or stop its turn if one is running.";
export const ROLLING = "This draft is being rolled back. Wait for the rollback to finish, then look at the draft again before you write.";
export const HELD = "The agent may write this draft. Take it back first (Agent writes ▾ › Take back).";
export const SAVE_FIRST = "Save first: the editor has unsaved changes.";

// Why Move waits on a draft handed to the agent, in the order the server refuses: a rollback, then the agent's work.
export function moveHeld(agent: { running: boolean; background: boolean; waiting: boolean; rolling: boolean }): string {
  if (agent.rolling) return ROLLING;
  return agent.running || agent.background || agent.waiting ? WRITING : HELD;
}

// The core's own answers, the first of each its safe default (`ANSWERS` in core/draft/carry/__init__.py).
export const ANSWERS: Readonly<Record<Answer, readonly string[]>> = {
  on_clash: ["rename", "reuse", "omit"],
  on_ref: ["bring", "cut", "leave"],
  on_left_ref: ["keep", "cut", "refuse"],
  on_duplicate_figure: ["drop", "keep"],
  on_math_conflict: ["target", "skip"],
};

export const QUESTIONS: Readonly<Record<Answer, string>> = {
  on_clash: "A different file of the same name is already beside the target",
  on_ref: "Cited outside the selection",
  on_left_ref: "Text that stays in the source still cites a block the move takes",
  on_duplicate_figure: "The target already shows this figure",
  on_math_conflict: "The target's math.md maps a span the carried text uses to different LaTeX",
};

export const WORDS: Readonly<Record<string, string>> = {
  rename: "Copy it under the first free name, and update the marker and its references",
  reuse: "Use the target's file and drop the carried one (the caption may describe a different picture)",
  omit: "Leave it out (its reference prints unresolved)",
  bring: "Bring it along",
  leave: "Leave it behind (its reference prints unresolved)",
  keep: "Keep it",
  cut: "Cut the references to it",
  refuse: "Refuse the move",
  drop: "Drop the carried marker and caption; the reference uses the target's figure",
  target: "Keep the target's row; the carried text is set the way the target sets it",
  skip: "Skip the block that uses it",
};

export const FILE_ACTIONS: Readonly<Record<string, string>> = {
  shared: "already in the shared figures/ folder: the files stay where they are, only the marker and caption travel",
  copied: "copied beside the target",
  reused: "the target already holds the same file, which is used",
  renamed: "copied beside the target under a new name",
  dropped: "the target already shows it, so the carried marker is dropped",
  omitted: "left out",
  missing: "the file is missing",
};

export const EVIDENCE: Readonly<Record<string, string>> = {
  copied: "evidence block copied",
  "target's": "already kept; the target's block stays",
  none: "no evidence block",
};

export const WRITES: Readonly<Record<string, string>> = { write: "changed", create: "created", append: "one entry appended" };

export function answerOf(flag: string): Answer {
  return flag.replace(/^--/, "").replaceAll("-", "_") as Answer;
}

// Unsaved text an editor kept when it was taken down: the carry reads the draft from disk, so it would be lost.
export function unsaved(draft: string): boolean {
  return buffers.has(bufferKey(draft));
}

export function nameOf(path: string): string {
  return path.split("/").pop()!;
}

export function stateOf(state: string): { word: string; why: string } {
  const [word, ...why] = state.split(": ");
  return { word: word!, why: why.join(": ") };
}

export function placed(position: CarryPosition): string {
  if (position.kind === "end") return "at the end";
  return `${position.kind} “${position.heading}”`;
}

function counted(count: number, one: string, many = `${one}s`): string {
  return `${count} ${count === 1 ? one : many}`;
}

export function blockCount(text: string): number {
  return touched(text, { first: 1, last: Number.MAX_SAFE_INTEGER }).blocks;
}

export function summary(plan: Pick<CarryPayload, "text" | "files" | "citekeys" | "reopened">): string {
  const figures = plan.files.filter((found) => found.kind === "figure" && found.action !== "dropped" && found.action !== "omitted").length;
  return [
    counted(blockCount(plan.text), "block"),
    ...(figures ? [counted(figures, "figure marker")] : []),
    counted(plan.citekeys.length, "citekey"),
    ...(plan.reopened.length ? [counted(plan.reopened.length, "paper reopened", "papers reopened")] : []),
    "citations checked",
  ].join(" · ");
}

export function undoneText(done: { restored: readonly string[]; deleted: readonly string[]; warnings: readonly string[] }): string {
  return [`Restored: ${done.restored.join(", ") || "none"}.`, `Deleted: ${done.deleted.join(", ")}.`, ...done.warnings].join("\n");
}
