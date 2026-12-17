import type { CurrentJob, JobState as AnyJobState } from "@/api/generated/api/job";
import validateCurrent from "@/api/generated/api/job.validate.js";
import type { SyncLine } from "@/api/generated/corpus/sync";
import validateSync from "@/api/generated/corpus/sync.validate.js";
import type { EnrichLine } from "@/api/generated/enrich";
import validateEnrich from "@/api/generated/enrich.validate.js";
import type { RunnerEvent } from "@/api/generated/webapp/job-event";
import validateRunner from "@/api/generated/webapp/job-event.validate.js";
import type { SseMessage } from "@/lib/sse";

import { getPayload, openStream, postJson, type Validator } from "./client";

// The sync lane's jobs: an assembly runs in a lane of its own, which `api/assemble.ts` follows.
export type Verb = Exclude<AnyJobState["verb"], "draft book assemble">;
export type JobState = AnyJobState & { verb: Verb };
export type CommandLine = SyncLine | EnrichLine;
export const RUNNER_KINDS: readonly string[] = ["job", "gap", "output", "closed"];

export interface SyncBody {
  reparse: boolean;
  remove_stale: boolean;
  confirmed: ("reparse" | "remove_stale")[];
}

export interface EnrichBody {
  stages?: string[];
  for_draft?: string;
  target: "host" | "docker";
}

// A line the page cannot validate is never shown raw: the reducer counts it instead.
export type JobMessage = { id: number | null; event: RunnerEvent | CommandLine } | { id: number | null; invalid: true };

const LINES: Record<Verb, Validator<CommandLine>> = { "corpus sync": validateSync, enrich: validateEnrich };

export function messageOf(verb: Verb, message: SseMessage): JobMessage {
  const id = message.id === null ? null : Number(message.id);
  let doc: unknown;
  try {
    doc = JSON.parse(message.data);
  } catch {
    return { id, invalid: true };
  }
  const validate: Validator<RunnerEvent | CommandLine> = RUNNER_KINDS.includes(message.event) ? validateRunner : LINES[verb];
  if (!validate(doc) || doc.kind !== message.event) return { id, invalid: true };
  return { id, event: doc };
}

export async function currentJob(): Promise<JobState | null> {
  return (await getPayload<CurrentJob>("/api/jobs/current", validateCurrent)).job as JobState | null;
}

async function started(path: string, body: SyncBody | EnrichBody): Promise<JobState> {
  return (await postJson<CurrentJob>(path, body, validateCurrent))!.job as JobState;
}

export function startSync(body: SyncBody): Promise<JobState> {
  return started("/api/corpus/sync", body);
}

export function startEnrich(body: EnrichBody): Promise<JobState> {
  return started("/api/enrich", body);
}

export async function cancelJob(id: string): Promise<JobState> {
  return (await postJson<CurrentJob>(`/api/jobs/${id}/cancel`, {}, validateCurrent))!.job as JobState;
}

export type JobReader = (onMessage: (message: JobMessage) => void) => Promise<void>;

export async function openJob(job: JobState, after: number, signal: AbortSignal): Promise<JobReader> {
  const read = await openStream(`/api/jobs/${job.id}/events?after=${after}`, undefined, signal);
  return (onMessage) => read((message) => onMessage(messageOf(job.verb, message)));
}
