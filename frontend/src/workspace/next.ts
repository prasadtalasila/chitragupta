import type { StepsEntry } from "@/api/generated/draft/dossier/status";

export type DraftNextEntry = NonNullable<StepsEntry["next"]>;
export type NextRule = DraftNextEntry["rule"];

// Where each of the core's rules leads. The core chooses the rule; the page only opens its step.
export const NEXT: Readonly<Record<NextRule, { step: string | null; label: string | null }>> = {
  scope: { step: "scope", label: "Open Scope" },
  "skeleton-planned": { step: "skeleton", label: "Open Skeleton" },
  skeleton: { step: "skeleton", label: "Open Skeleton" },
  expanding: { step: "skeleton", label: "Expand" },
  unwritten: { step: "content", label: "Hand to agent" },
  gate: { step: "content", label: "Show it" },
  unchecked: { step: null, label: null },
  unreviewed: { step: "report", label: "Open Report" },
  "review-stale": { step: "report", label: "Open Report" },
  findings: { step: "report", label: "Open Report" },
  render: { step: "render", label: "Open Render" },
  "library-changed": { step: "upkeep", label: "Open Upkeep" },
  done: { step: null, label: null },
};
