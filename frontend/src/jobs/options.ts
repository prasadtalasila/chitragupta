import type { EnrichBody, SyncBody } from "@/api/jobs";

export type Destructive = "reparse" | "remove_stale";

// The CLI's stage order; a Python test pins it to core/corpus/enrich/run.py's STAGE_ORDER.
export const STAGES = ["docling", "embed", "bertopic", "extract-keywords", "seed-topics", "converge", "topic-graph"] as const;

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

// What each section shows it will run, as a person would type it.
export function syncCommand(form: SyncForm): string {
  return ["chitragupta corpus sync", ...(form.reparse ? ["--reparse"] : []), ...(form.removeStale ? ["--remove-stale"] : [])].join(" ");
}

export function enrichCommand(form: EnrichForm): string {
  const body = enrichBody(form);
  const words = ["chitragupta enrich"];
  if (body.target !== "host") words.push(`--target ${body.target}`);
  if (body.stages) words.push(`--stages ${body.stages.join(",")}`);
  if (body.for_draft) words.push(`--for-draft ${body.for_draft}`);
  return words.join(" ");
}
