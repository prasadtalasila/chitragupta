import { flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { adoptToken, Refusal } from "@/api/client";
import { streamProblem, useJobsStore } from "@/stores/jobs";
import { useCorpusStore } from "@/stores/corpus";
import { useDetailStore } from "@/stores/detail";
import { useLandingStore } from "@/stores/landing";
import { usePaperStore } from "@/stores/paper";
import { useStatusStore } from "@/stores/status";

import { calls, ENDED, ID, job, jobsServer, line, OVERVIEW_KEY, runner, START, syncResult } from "./jobs-data";

const END = runner({ kind: "job", job: job({ ...ENDED, outcome: "result", exit_code: 0 }) });
const SYNC_BODY = { reparse: false, remove_stale: false, confirmed: [] };

beforeEach(() => {
  setActivePinia(createPinia());
  sessionStorage.setItem("chitragupta.token", "t");
  adoptToken(window);
});

afterEach(() => {
  useJobsStore().detach();
  vi.useRealTimers();
});

async function settled() {
  for (let round = 0; round < 5; round += 1) await flushPromises();
}

describe("finding a job again", () => {
  it("attaches to the running job a reload finds, from its first line", async () => {
    const fetcher = jobsServer({ current: job(), streams: [[runner({ kind: "job", job: job() }), line(1, START)]] });
    const jobs = useJobsStore();
    await jobs.load();
    await settled();
    expect(calls(fetcher, `/api/jobs/${ID}/events?after=0`)).toHaveLength(1);
    expect(jobs.view.lastId).toBe(1);
    expect(jobs.running).toBe(true);
    expect(jobs.announcement).toBe("");
    await jobs.load();
    expect(calls(fetcher, "/api/jobs/current")).toHaveLength(1);
  });

  it("does nothing with no job, or with a server that does not answer", async () => {
    jobsServer({ current: null });
    const jobs = useJobsStore();
    await jobs.load();
    expect(jobs.view.job).toBeNull();
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("down")));
    await jobs.find();
    expect(jobs.view.job).toBeNull();
  });
});

describe("starting", () => {
  it("starts a sync, follows it to its end, and refreshes every read view that was loaded", async () => {
    jobsServer({ streams: [[line(1, START), line(2, { kind: "stale", citekey: OVERVIEW_KEY, detail: "gone" }), line(3, syncResult()), END]] });
    const jobs = useJobsStore();
    const status = useStatusStore();
    const landing = useLandingStore();
    const corpus = useCorpusStore();
    corpus.summary = { view: "summary" } as never;
    const paper = usePaperStore();
    status.summaryState = "ready";
    landing.state = "ready";
    const spied = [vi.spyOn(status, "refresh").mockResolvedValue(), vi.spyOn(landing, "load").mockResolvedValue(), vi.spyOn(paper, "forget"), vi.spyOn(useDetailStore(), "forgetFigures")];
    await jobs.start("corpus sync", SYNC_BODY);
    await settled();
    expect(jobs.view.job?.state).toBe("ended");
    expect(jobs.ledgerEpoch).toBe(1);
    expect(jobs.seen).toBe(false);
    expect(jobs.announcement).toBe("Sync ended: Synced.");
    expect(jobs.lastStale).toEqual([{ citekey: OVERVIEW_KEY, detail: "gone" }]);
    for (const spy of spied) expect(spy).toHaveBeenCalledTimes(1);
    expect(corpus.summary).toBeNull();
  });

  it("announces the start once, and not each line", async () => {
    jobsServer({ streams: [[line(1, START), line(2, { kind: "notice", channel: "report", text: "n" })]] });
    const jobs = useJobsStore();
    await jobs.start("corpus sync", SYNC_BODY);
    await settled();
    expect(jobs.announcement).toBe("Sync started.");
  });

  it("asks nothing again of a read view never loaded, forgets a summary only the search read, and keeps no stale keys from an enrich", async () => {
    const enrichEnd = runner({ kind: "job", job: job({ ...ENDED, verb: "enrich", outcome: "refusal", exit_code: 1 }) });
    jobsServer({ start: { body: { job: job({ verb: "enrich" }) } }, streams: [[enrichEnd]] });
    const jobs = useJobsStore();
    jobs.show(true);
    const refresh = vi.spyOn(useStatusStore(), "refresh");
    const load = vi.spyOn(useLandingStore(), "load");
    useCorpusStore().summary = { view: "summary" } as never;
    await jobs.start("enrich", { target: "host" });
    await settled();
    expect(jobs.announcement).toBe("Enrich ended: Refused.");
    expect(jobs.seen).toBe(true);
    expect(jobs.lastStale).toBeNull();
    expect(refresh).not.toHaveBeenCalled();
    expect(load).not.toHaveBeenCalled();
    expect(useCorpusStore().summary).toBeNull();
  });

  it("shows a refused start and, when a job already runs, attaches to that one", async () => {
    const fetcher = jobsServer({ start: { body: { refusal: { reason: "conflict", message: "A sync or enrich is already running in this webapp.", exit_code: 1 } }, status: 409 }, current: job(), streams: [[]] });
    const jobs = useJobsStore();
    await jobs.start("corpus sync", SYNC_BODY);
    expect(jobs.notice).toBe("A sync or enrich is already running in this webapp.");
    expect(calls(fetcher, "/api/jobs/current")).toHaveLength(1);
    expect(jobs.view.job?.id).toBe(ID);
    expect(jobs.starting).toBe(false);
  });

  it("shows a 422 and attaches to nothing", async () => {
    const fetcher = jobsServer({ start: { body: { detail: [{ loc: ["body"], msg: "Value error, `remove_stale` changes what your corpus keeps; confirm it first" }] }, status: 422 } });
    const jobs = useJobsStore();
    await jobs.start("corpus sync", SYNC_BODY);
    expect(jobs.notice).toContain("confirm it first");
    expect(calls(fetcher, "/api/jobs/current")).toHaveLength(0);
  });
});

describe("stopping", () => {
  it("asks once for a running job and takes the server's answer", async () => {
    const fetcher = jobsServer({ current: job(), streams: [[]] });
    const jobs = useJobsStore();
    await jobs.load();
    await jobs.cancel();
    expect(calls(fetcher, `/api/jobs/${ID}/cancel`)).toHaveLength(1);
    expect(jobs.view.job?.state).toBe("cancelling");
    await jobs.cancel();
    expect(calls(fetcher, `/api/jobs/${ID}/cancel`)).toHaveLength(1);
  });

  it("does nothing with no job, and keeps a newer state the stream already brought", async () => {
    const fetcher = jobsServer({ cancel: { body: { job: job({ state: "cancelling" }) } } });
    const jobs = useJobsStore();
    await jobs.cancel();
    expect(calls(fetcher, "/api/jobs/")).toHaveLength(0);
    jobs.view.job = job();
    const pending = jobs.cancel();
    jobs.view.job = job({ ...ENDED, outcome: "interrupted" });
    await pending;
    expect(jobs.view.job.state).toBe("ended");
  });

  it("leaves an end the stop's reply reports to the stream, so the end still refreshes the reads", async () => {
    jobsServer({ cancel: { body: { job: job({ ...ENDED, outcome: "interrupted" }) }, status: 200 } });
    const jobs = useJobsStore();
    jobs.view.job = job();
    await jobs.cancel();
    expect(jobs.view.job.state).toBe("running");
    jobs.receive({ id: null, event: { kind: "job", job: job({ ...ENDED, outcome: "interrupted" }) } });
    expect(jobs.ledgerEpoch).toBe(1);
  });

  it("shows why a stop was refused", async () => {
    jobsServer({ cancel: { body: { refusal: { reason: "not_found", message: "No job with that id in this webapp.", exit_code: 1 } }, status: 404 } });
    const jobs = useJobsStore();
    jobs.view.job = job();
    await jobs.cancel();
    expect(jobs.notice).toBe("No job with that id in this webapp.");
    expect(jobs.stopping).toBe(false);
  });
});

describe("the stream", () => {
  it("attaches again after a drop with the last line it holds, on the agent's schedule, until the job ends", async () => {
    vi.useFakeTimers();
    const fetcher = jobsServer({ current: job(), streams: [[line(1, START)], 503, [line(2, { kind: "notice", channel: "report", text: "n" }), END]] });
    const jobs = useJobsStore();
    await jobs.load();
    await settled();
    expect(jobs.offline).toBe(true);
    await vi.advanceTimersByTimeAsync(1000);
    await settled();
    expect(jobs.offline).toBe(true);
    await vi.advanceTimersByTimeAsync(2000);
    await settled();
    expect(calls(fetcher, `/api/jobs/${ID}/events`).map(([path]) => path)).toEqual([
      `/api/jobs/${ID}/events?after=0`,
      `/api/jobs/${ID}/events?after=1`,
      `/api/jobs/${ID}/events?after=1`,
    ]);
    expect(jobs.offline).toBe(false);
    expect(jobs.view.job?.state).toBe("ended");
    expect(jobs.control.timer).toBeNull();
  });

  it.each([
    [401, "The server refused this page (401)."],
    [404, "The server no longer knows this job; it may have restarted."],
  ])("stops attaching on a %i", async (status, said) => {
    jobsServer({ current: job(), streams: [status] });
    const jobs = useJobsStore();
    await jobs.load();
    await settled();
    expect(jobs.problem).toContain(said);
    expect(jobs.control.timer).toBeNull();
  });

  it("drops a line it already applied", () => {
    const jobs = useJobsStore();
    jobs.view.job = job();
    const notice = { id: 1, event: { kind: "notice", channel: "report", text: "once" } } as const;
    jobs.receive(notice);
    jobs.receive(notice);
    expect(jobs.view.notices).toEqual(["once"]);
  });

  it("lets a stream it replaced end quietly", () => {
    const jobs = useJobsStore();
    jobs.view.job = job();
    jobs.control.controller = new AbortController();
    jobs.lost(new AbortController(), new TypeError("network"));
    expect(jobs.offline).toBe(false);
    expect(jobs.control.timer).toBeNull();
  });

  it("keeps the reader's error from a broken stream as a reason to retry", async () => {
    vi.useFakeTimers();
    jobsServer({ current: job(), streams: [[line(1, START), "event: notice\ndata: {nope}\n\n"]] });
    const jobs = useJobsStore();
    await jobs.load();
    const read = vi.fn().mockRejectedValue(new TypeError("network"));
    const controller = new AbortController();
    jobs.control.controller = controller;
    await jobs.pump(read, controller);
    expect(jobs.offline).toBe(true);
    expect(jobs.problem).toBeNull();
  });
});

describe("why a stream stopped", () => {
  it.each([
    [new TypeError("x"), null],
    [new Refusal("no answer"), null],
    [new Refusal("503"), null],
    [new Refusal("403"), "The server refused this page (403)."],
    [new Refusal("shape", "/kind"), "The job's progress could not be read (shape)."],
  ])("%s", (error, said) => {
    const found = streamProblem(error);
    if (said === null) expect(found).toBeNull();
    else expect(found).toContain(said);
  });
});

it("marks the outcome seen when the page opens, and not when it closes", () => {
  const jobs = useJobsStore();
  jobs.seen = false;
  jobs.show(true);
  expect([jobs.shown, jobs.seen]).toEqual([true, true]);
  jobs.seen = false;
  jobs.show(false);
  expect([jobs.shown, jobs.seen]).toEqual([false, false]);
});

it("drops every cached paper but the one shown, and reads that one again", () => {
  const paper = usePaperStore();
  const ready = { state: "ready" as const, payload: null, problem: null };
  paper.$patch({ entries: { [OVERVIEW_KEY]: ready, other: ready }, order: ["other", OVERVIEW_KEY], shown: OVERVIEW_KEY });
  const retry = vi.spyOn(paper, "retry").mockResolvedValue();
  paper.forget();
  expect(Object.keys(paper.entries)).toEqual([OVERVIEW_KEY]);
  expect(paper.order).toEqual([OVERVIEW_KEY]);
  expect(retry).toHaveBeenCalledWith(OVERVIEW_KEY);
  paper.$patch({ shown: null });
  retry.mockClear();
  paper.forget();
  expect(paper.entries).toEqual({});
  expect(retry).not.toHaveBeenCalled();
});
