import type { EnrichBody, SyncBody } from "@/api/jobs";

export type Destructive = "reparse" | "remove_stale";

// The CLI's stage order; a Python test pins it to core/corpus/enrich/run.py's STAGE_ORDER.
export const STAGES = ["docling", "embed", "bertopic", "extract-keywords", "seed-topics", "converge", "topic-graph"] as const;

// Each stage as the form names it.
export const STAGE_WORDS: Readonly<Record<(typeof STAGES)[number], string>> = {
  docling: "Parse layout and passages (Docling)",
  embed: "Build the semantic index",
  bertopic: "Cluster the papers into topics",
  "extract-keywords": "Gather the papers' own keywords",
  "seed-topics": "Match your seed topics",
  converge: "Join seed and emergent topics",
  "topic-graph": "Build the topic graph",
};

export const TARGET_WORDS: Readonly<Record<"host" | "docker", string>> = { host: "On this machine", docker: "In Docker" };

export interface SyncForm {
  reparse: boolean;
  removeStale: boolean;
}

export interface EnrichForm {
  stages: string[];
  forDraft: string;
  target: "host" | "docker";
}

export type SyncChoice = { body: SyncBody } | { needsConfirmation: Destructive[] };

export function checked(form: SyncForm): Destructive[] {
  return [...(form.reparse ? ["reparse" as const] : []), ...(form.removeStale ? ["remove_stale" as const] : [])];
}

// The one place the rule lives: a body never carries a destructive flag the person did not confirm.
export function syncBody(form: SyncForm, confirmed: readonly Destructive[]): SyncChoice {
  const wanted = checked(form);
  if (wanted.some((name) => !confirmed.includes(name))) return { needsConfirmation: wanted };
  return { body: { reparse: form.reparse, remove_stale: form.removeStale, confirmed: wanted } };
}

export function enrichBody(form: EnrichForm): EnrichBody {
  const stages = STAGES.filter((stage) => form.stages.includes(stage));
  return {
    target: form.target,
    ...(stages.length ? { stages } : {}),
    ...(form.forDraft ? { for_draft: form.forDraft } : {}),
  };
}
