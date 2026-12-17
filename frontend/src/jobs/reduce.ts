import type { CommandLine, JobMessage, JobState } from "@/api/jobs";
import type { RunnerEvent } from "@/api/generated/webapp/job-event";

export type Terminal = Extract<CommandLine, { kind: "result" | "refusal" | "interrupted" | "error" }>;

export interface Progress {
  done: number;
  total: number;
  label: string;
}

export interface StageView {
  name: string;
  status: "running" | "ok" | "partial" | "skipped" | "error";
  progress: Progress | null;
}

export interface Listed {
  citekey: string;
  detail: string;
}

export interface JobView {
  job: JobState | null;
  lastId: number;
  progress: Progress | null;
  stages: StageView[];
  notices: string[];
  // A serial sync prints no progress line, only one `parsed` line a document.
  parsed: number;
  stale: Listed[];
  terminal: Terminal | null;
  missed: number;
  invalid: number;
  closed: "slow" | "server_stopping" | null;
}

export function emptyView(job: JobState | null = null): JobView {
  return { job, lastId: 0, progress: null, stages: [], notices: [], parsed: 0, stale: [], terminal: null, missed: 0, invalid: 0, closed: null };
}

function progressed(view: JobView, found: Progress, stage?: string): void {
  view.progress = found;
  const current = view.stages.find((each) => each.name === stage);
  if (current) current.progress = found;
}

function applyLine(view: JobView, line: CommandLine): void {
  switch (line.kind) {
    case "start":
      // The job's state carries the command only from its next `job` event: the start line has it now.
      if (view.job) view.job = { ...view.job, command: line.command };
      return;
    case "notice":
      view.notices.push(line.text);
      return;
    case "parsing":
      return progressed(view, { done: 0, total: line.count, label: "" });
    case "progress":
      if ("stage" in line) return progressed(view, { done: line.done, total: line.total, label: line.item }, line.stage);
      return progressed(view, { done: line.done, total: line.total, label: line.citekey });
    case "embed_reached":
      return progressed(view, { done: line.position, total: line.total, label: line.citekey }, "embed");
    case "stage":
      view.progress = null;
      view.stages.push({ name: line.name, status: "running", progress: null });
      return;
    case "stage_result":
      view.stages.filter((each) => each.name === line.name).forEach((each) => (each.status = line.status));
      return;
    case "parsed":
      view.parsed += 1;
      return;
    case "stale":
      view.stale.push({ citekey: line.citekey, detail: line.detail });
      return;
    case "result":
    case "refusal":
    case "interrupted":
    case "error":
      view.terminal = line;
      return;
  }
}

function applyRunner(view: JobView, event: RunnerEvent): void {
  if (event.kind === "job") view.job = event.job as JobState;
  else if (event.kind === "gap") view.missed += event.missed;
  else if (event.kind === "output") view.notices.push(event.text);
  else view.closed = event.why;
}

const RUNNER = new Set(["job", "gap", "output", "closed"]);

// A line at or below the last one applied is a replay, dropped as the agent's reducer drops a replayed seq.
export function applyMessage(view: JobView, message: JobMessage): boolean {
  if (message.id !== null && message.id <= view.lastId) return false;
  if (message.id !== null) view.lastId = message.id;
  if ("invalid" in message) view.invalid += 1;
  else if (RUNNER.has(message.event.kind)) applyRunner(view, message.event as RunnerEvent);
  else applyLine(view, message.event as CommandLine);
  return true;
}

const VERBS = { "corpus sync": ["Syncing", "Sync", "Synced"], enrich: ["Enriching", "Enrich", "Enriched"] } as const;
const ENDED = { refusal: "Refused", interrupted: "Stopped", stopped: "Stopped", error: "Failed" } as const;

export function outcomeWord(job: JobState): string {
  if (job.outcome === null || job.outcome === "result") return VERBS[job.verb][2];
  return ENDED[job.outcome];
}

// The status bar's words for a job: its progress while it runs, one word once it ends.
export function statusLine(view: JobView, narrow: boolean): string | null {
  const job = view.job;
  if (job === null) return null;
  if (job.state === "ended") return outcomeWord(job);
  if (job.state === "cancelling") return "Stopping…";
  const [doing, short] = VERBS[job.verb];
  const stage = view.stages.at(-1);
  if (job.verb === "enrich" && stage) return narrow ? `${short}: ${stage.name}` : `${doing}: ${stage.name}`;
  const found = view.progress;
  if ((found === null || found.total === 0) && view.parsed) return narrow ? `${short}: ${view.parsed}` : `${doing}: ${view.parsed} parsed`;
  if (found === null || found.total === 0) return `${doing}…`;
  return narrow ? `${short} ${found.done}/${found.total}` : `${doing} ${found.done} of ${found.total}`;
}
