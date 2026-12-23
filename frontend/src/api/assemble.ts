import type { CurrentJob, JobState } from "@/api/generated/api/job";
import validateCurrent from "@/api/generated/api/job.validate.js";
import type { BookStatusPayload } from "@/api/generated/draft/book/status";

import { getPayload, postJson } from "./client";
import { at } from "./steps";

export type AssembleJob = JobState & { verb: "draft book assemble" };

export interface AssembleBody {
  book: string;
  author?: string;
  pdf: boolean;
  style: boolean;
  verbatim: boolean;
  confirmed: true;
}

// The assembly lane's job, the running one or the last to end in this server; null when there has been none.
export async function currentAssembly(): Promise<AssembleJob | null> {
  return (await getPayload<CurrentJob>("/api/jobs/current?lane=assemble", validateCurrent)).job as AssembleJob | null;
}

export async function startAssembly(body: AssembleBody): Promise<AssembleJob> {
  return (await postJson<CurrentJob>("/api/draft/book/assemble", body, validateCurrent))!.job as AssembleJob;
}

export async function stopAssembly(id: string): Promise<AssembleJob> {
  return (await postJson<CurrentJob>(`/api/jobs/${id}/cancel`, {}, validateCurrent))!.job as AssembleJob;
}

// The last assembly's status file. Loaded on first use, to keep its validator out of the initial JS (the 170 KB budget).
export async function assemblyOf(book: string): Promise<BookStatusPayload> {
  const { default: validate } = await import("@/api/generated/draft/book/status.validate.js");
  return getPayload(at("/api/draft/book/status", { book }), validate);
}
