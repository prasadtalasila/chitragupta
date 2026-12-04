import { beforeEach, describe, expect, it, vi } from "vitest";

import { adoptToken } from "@/api/client";
import { cancelJob, currentJob, messageOf, openJob, startEnrich, startSync, type JobMessage } from "@/api/jobs";
import { checked, enrichBody, enrichCommand, STAGES, syncBody, syncCommand, type Destructive } from "@/jobs/options";
import { applyMessage, emptyView, outcomeWord, statusLine } from "@/jobs/reduce";

import { ENRICH_START, ID, job, jobsServer, line, OVERVIEW_KEY, refusal, runner, START, SYNC_KEY, syncResult } from "./jobs-data";

const BOXES = [
  { reparse: false, removeStale: false },
  { reparse: true, removeStale: false },
  { reparse: false, removeStale: true },
  { reparse: true, removeStale: true },
];
const CONFIRMED: Destructive[][] = [[], ["reparse"], ["remove_stale"], ["reparse", "remove_stale"]];

describe("the sync body", () => {
  it.each(BOXES.flatMap((form) => CONFIRMED.map((confirmed) => [form, confirmed] as const)))("never carries an unconfirmed flag: %j with %j", (form, confirmed) => {
    const choice = syncBody(form, confirmed);
    const wanted = checked(form);
    if ("body" in choice) {
      expect(wanted.every((name) => confirmed.includes(name))).toBe(true);
      expect(choice.body).toEqual({ reparse: form.reparse, remove_stale: form.removeStale, confirmed: wanted });
      for (const name of ["reparse", "remove_stale"] as const) if (choice.body[name]) expect(choice.body.confirmed).toContain(name);
    } else {
      expect(choice.needsConfirmation).toEqual(wanted);
      expect(wanted.some((name) => !confirmed.includes(name))).toBe(true);
    }
  });

  it("shows the command each form runs", () => {
    expect(syncCommand(BOXES[0]!)).toBe("chitragupta corpus sync");
    expect(syncCommand(BOXES[3]!)).toBe("chitragupta corpus sync --reparse --remove-stale");
  });
});

describe("the enrich body", () => {
  it("sends every stage by sending none, and the stages in the CLI's order", () => {
    expect(STAGES).toHaveLength(7);
    expect(enrichBody({ stages: [], forDraft: "", target: "host" })).toEqual({ target: "host" });
    expect(enrichBody({ stages: ["seed-topics", "docling"], forDraft: "content/drafts/a.md", target: "docker" })).toEqual({
      target: "docker",
      stages: ["docling", "seed-topics"],
      for_draft: "content/drafts/a.md",
    });
    expect(enrichCommand({ stages: [], forDraft: "", target: "host" })).toBe("chitragupta enrich");
    expect(enrichCommand({ stages: ["embed"], forDraft: "content/drafts/a.md", target: "docker" })).toBe(
      "chitragupta enrich --target docker --stages embed --for-draft content/drafts/a.md",
    );
  });
});

function message(id: number | null, event: unknown): JobMessage {
  return { id, event } as JobMessage;
}

describe("the job reducer", () => {
  it("takes the command from the start line, and ignores a start line with no job", () => {
    const view = emptyView(job({ command: null }));
    applyMessage(view, message(1, START));
    expect(view.job?.command).toBe(START.command);
    const bare = emptyView();
    applyMessage(bare, message(1, START));
    expect(bare.job).toBeNull();
  });

  it("draws a sync from its lines, drops a replayed one and counts what it cannot show", () => {
    const view = emptyView(job());
    const lines = [
      message(1, START),
      message(2, { kind: "notice", channel: "report", text: "Reading" }),
      message(3, { kind: "parsing", count: 2, workers: 1 }),
      message(4, { kind: "progress", done: 1, total: 2, citekey: SYNC_KEY, outcome: "parsed" }),
      message(5, { kind: "stale", citekey: OVERVIEW_KEY, detail: "(not in the bib)" }),
      message(6, { kind: "output", text: "a library line" }),
      { id: 7, invalid: true } as const,
      message(null, { kind: "gap", missed: 3 }),
      message(8, syncResult()),
      message(null, { kind: "closed", why: "slow" }),
      message(null, { kind: "job", job: job({ state: "ended", outcome: "result", exit_code: 0 }) }),
    ];
    expect(lines.map((each) => applyMessage(view, each))).toEqual(Array(lines.length).fill(true));
    expect(applyMessage(view, message(4, { kind: "notice", channel: "report", text: "again" }))).toBe(false);
    expect(view.lastId).toBe(8);
    expect(view.progress).toEqual({ done: 1, total: 2, label: SYNC_KEY });
    expect(view.notices).toEqual(["Reading", "a library line"]);
    expect(view.stale).toEqual([{ citekey: OVERVIEW_KEY, detail: "(not in the bib)" }]);
    expect([view.invalid, view.missed, view.closed]).toEqual([1, 3, "slow"]);
    expect(view.terminal?.kind).toBe("result");
    expect(view.job?.state).toBe("ended");
  });

  it("draws an enrich's stages, each with its own progress", () => {
    const view = emptyView(job({ verb: "enrich" }));
    for (const each of [
      message(1, ENRICH_START),
      message(2, { kind: "stage", name: "docling" }),
      message(3, { kind: "progress", stage: "docling", done: 1, total: 4, item: SYNC_KEY }),
      message(4, { kind: "stage_result", name: "docling", status: "ok", detail: "done" }),
      message(5, { kind: "stage", name: "embed" }),
      message(6, { kind: "embed_reached", position: 2, total: 5, citekey: OVERVIEW_KEY }),
      message(7, { kind: "progress", stage: "elsewhere", done: 1, total: 1, item: "x" }),
      message(8, { kind: "embed_done", outcome: "embedded", chunks: 3 }),
    ])
      applyMessage(view, each);
    expect(view.stages).toEqual([
      { name: "docling", status: "ok", progress: { done: 1, total: 4, label: SYNC_KEY } },
      { name: "embed", status: "running", progress: { done: 2, total: 5, label: OVERVIEW_KEY } },
    ]);
    expect(statusLine(view, false)).toBe("Enriching: embed");
    expect(statusLine(view, true)).toBe("Enrich: embed");
  });

  it.each(["refusal", "interrupted", "error"])("keeps a %s line as the job's last word", (kind) => {
    const view = emptyView(job());
    const terminal = kind === "refusal" ? refusal("writer_busy", "held") : kind === "interrupted" ? { kind, detail: "0/2" } : { kind, message: "boom" };
    applyMessage(view, message(1, terminal));
    expect(view.terminal).toEqual(terminal);
  });

  it("words the status bar's line by state, width and outcome", () => {
    expect(statusLine(emptyView(), false)).toBeNull();
    const view = emptyView(job());
    expect(statusLine(view, false)).toBe("Syncing…");
    applyMessage(view, message(1, { kind: "parsing", count: 0, workers: 1 }));
    expect(statusLine(view, false)).toBe("Syncing…");
    applyMessage(view, message(2, { kind: "progress", done: 120, total: 400, citekey: SYNC_KEY, outcome: "parsed" }));
    expect(statusLine(view, false)).toBe("Syncing 120 of 400");
    expect(statusLine(view, true)).toBe("Sync 120/400");
    const serial = emptyView(job());
    applyMessage(serial, message(1, { kind: "parsed", citekey: SYNC_KEY }));
    expect([statusLine(serial, false), statusLine(serial, true)]).toEqual(["Syncing: 1 parsed", "Sync: 1"]);
    expect(statusLine(emptyView(job({ verb: "enrich" })), false)).toBe("Enriching…");
    expect(statusLine(emptyView(job({ state: "cancelling" })), false)).toBe("Stopping…");
    expect(statusLine(emptyView(job({ state: "ended", outcome: "result" })), false)).toBe("Synced");
  });

  it.each([
    [{ outcome: "result" }, "Synced"],
    [{ outcome: "result", verb: "enrich" }, "Enriched"],
    [{ outcome: null }, "Synced"],
    [{ outcome: "refusal" }, "Refused"],
    [{ outcome: "interrupted" }, "Stopped"],
    [{ outcome: "stopped" }, "Stopped"],
    [{ outcome: "error" }, "Failed"],
  ] as const)("says %j as %s", (overrides, word) => {
    expect(outcomeWord(job(overrides))).toBe(word);
  });
});

describe("a job stream's messages", () => {
  it("validates each line with its own verb's schema and the runner's events with theirs", () => {
    const sync = job();
    expect(messageOf("corpus sync", { id: "1", event: "start", data: JSON.stringify(START) })).toEqual({ id: 1, event: START });
    expect(messageOf("enrich", { id: "1", event: "start", data: JSON.stringify(START) })).toEqual({ id: 1, invalid: true });
    expect(messageOf("corpus sync", { id: null, event: "job", data: JSON.stringify({ kind: "job", job: sync }) })).toEqual({ id: null, event: { kind: "job", job: sync } });
    expect(messageOf("corpus sync", { id: "2", event: "notice", data: "{nope" })).toEqual({ id: 2, invalid: true });
    expect(messageOf("corpus sync", { id: null, event: "gap", data: JSON.stringify({ kind: "output", text: "x" }) })).toEqual({ id: null, invalid: true });
    expect(messageOf("corpus sync", { id: "3", event: "job", data: JSON.stringify(START) })).toEqual({ id: 3, invalid: true });
  });
});

describe("the job routes", () => {
  beforeEach(() => {
    sessionStorage.setItem("chitragupta.token", "t");
    adoptToken(window);
  });

  it("starts, finds, stops and reads a job, each answer validated", async () => {
    const fetcher = jobsServer({ current: job(), streams: [[line(1, START), runner({ kind: "gap", missed: 1 })]] });
    expect(await currentJob()).toEqual(job());
    expect(await startSync({ reparse: false, remove_stale: false, confirmed: [] })).toEqual(job());
    expect(await startEnrich({ target: "host" })).toEqual(job());
    expect((await cancelJob(ID)).state).toBe("cancelling");
    const read = await openJob(job(), 4, new AbortController().signal);
    const seen: JobMessage[] = [];
    await read((found) => seen.push(found));
    expect(seen).toEqual([{ id: 1, event: START }, { id: null, event: { kind: "gap", missed: 1 } }]);
    const paths = fetcher.mock.calls.map(([path, init]) => [path, (init as RequestInit).method ?? "GET"]);
    expect(paths).toEqual([
      ["/api/jobs/current", "GET"],
      ["/api/corpus/sync", "POST"],
      ["/api/enrich", "POST"],
      [`/api/jobs/${ID}/cancel`, "POST"],
      [`/api/jobs/${ID}/events?after=4`, "GET"],
    ]);
  });

  it("refuses an answer that is not a job", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, status: 200, json: () => Promise.resolve({ job: { id: 1 } }) }));
    await expect(currentJob()).rejects.toMatchObject({ code: "shape" });
  });
});
