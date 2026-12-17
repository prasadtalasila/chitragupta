import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { POLL, useAssembleStore } from "@/stores/assemble";
import { useConsoleStore } from "@/stores/console";

import { assembleJob, assembly, BOOK, bookServer, type BookPlan, JOB_ID } from "./book-data";

const OPTIONS = { pdf: true, style: false, verbatim: false };
const ENDED = { state: "ended", ended_at: "2026-12-17T21:47:11+00:00", outcome: "result", exit_code: 0 };

function bodyOf(fetcher: ReturnType<typeof bookServer>, path: string): unknown {
  const [, init] = fetcher.mock.calls.find(([asked]) => asked === path)! as unknown as [string, RequestInit];
  return JSON.parse(String(init.body));
}

function asked(fetcher: ReturnType<typeof bookServer>, part: string): number {
  return fetcher.mock.calls.filter(([path]) => String(path).includes(part)).length;
}

beforeEach(() => {
  vi.useFakeTimers();
  setActivePinia(createPinia());
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
});

afterEach(() => {
  useAssembleStore().detach();
  vi.useRealTimers();
});

describe("finding the assembly again", () => {
  it("finds no job when there has been none, and polls nothing", async () => {
    const fetcher = bookServer();
    const store = useAssembleStore();
    await store.attach(BOOK);
    expect([store.job, store.running, store.offline, store.book]).toEqual([null, false, false, BOOK]);
    await vi.advanceTimersByTimeAsync(POLL * 3);
    expect(fetcher.mock.calls.map(([path]) => path).sort()).toEqual(["/api/draft/book/status?book=content%2Fdrafts%2Ftwin-basics", "/api/jobs/current?lane=assemble"]);
  });

  it("follows a running job after a reload, asking the lane and the status file each second until it ends, then the pipeline", async () => {
    const plan: BookPlan = { job: assembleJob() };
    const fetcher = bookServer(plan);
    const store = useAssembleStore();
    await store.attach(BOOK);
    expect(store.running).toBe(true);
    await vi.advanceTimersByTimeAsync(POLL);
    expect([asked(fetcher, "book/status"), asked(fetcher, "pipeline=true")]).toEqual([2, 0]);
    plan.job = assembleJob(ENDED);
    await vi.advanceTimersByTimeAsync(POLL);
    expect([store.running, store.job!.outcome, asked(fetcher, "book/status"), asked(fetcher, "pipeline=true")]).toEqual([false, "result", 3, 1]);
    await vi.advanceTimersByTimeAsync(POLL * 3);
    expect(asked(fetcher, "book/status")).toBe(3);
  });

  it("closes the console entry and reads the pipeline when a run ended while the page was away", async () => {
    const plan: BookPlan = {};
    const fetcher = bookServer(plan);
    const store = useAssembleStore();
    await store.start(BOOK, OPTIONS);
    plan.job = assembleJob();
    await vi.advanceTimersByTimeAsync(POLL);
    store.detach();
    plan.job = assembleJob(ENDED);
    await vi.advanceTimersByTimeAsync(POLL * 3);
    expect([useConsoleStore().entries[0]!.running, asked(fetcher, "pipeline=true")]).toEqual([true, 0]);
    await store.attach(BOOK);
    await vi.advanceTimersByTimeAsync(0);
    expect(useConsoleStore().entries[0]).toMatchObject({ running: false, failed: false, ended: "Assembly finished." });
    expect(asked(fetcher, "pipeline=true")).toBe(1);
  });

  it("keeps a finished job of the lane, which the page reads as the last run's", async () => {
    bookServer({ job: assembleJob(ENDED) });
    const store = useAssembleStore();
    await store.attach(BOOK);
    expect([store.running, store.job!.state]).toEqual([false, "ended"]);
  });

  it("says the server is not answering, and stays quiet", async () => {
    const fetcher = bookServer({ job: "offline" });
    const store = useAssembleStore();
    await store.attach(BOOK);
    expect([store.job, store.offline]).toEqual([null, true]);
    await vi.advanceTimersByTimeAsync(POLL * 3);
    expect(asked(fetcher, "book/status")).toBe(1);
    expect(asked(fetcher, "lane=assemble")).toBe(1);
  });

  it("asks again after a poll the server did not answer, and goes on once it does", async () => {
    const plan: BookPlan = { job: assembleJob() };
    bookServer(plan);
    const store = useAssembleStore();
    await store.attach(BOOK);
    plan.job = "offline";
    await vi.advanceTimersByTimeAsync(POLL);
    expect([store.offline, store.running]).toEqual([true, true]);
    plan.job = assembleJob();
    await vi.advanceTimersByTimeAsync(POLL);
    expect([store.offline, store.running]).toEqual([false, true]);
  });

  it("stops asking when the page leaves, and a job that is not this book's is still the lane's", async () => {
    const fetcher = bookServer({ job: assembleJob({ subject: "content/drafts/other" }) });
    const store = useAssembleStore();
    await store.attach(BOOK);
    expect([store.running, store.job!.subject]).toEqual([true, "content/drafts/other"]);
    store.detach();
    await vi.advanceTimersByTimeAsync(POLL * 3);
    expect(asked(fetcher, "lane=assemble")).toBe(1);
  });
});

describe("starting and stopping", () => {
  it("sends the options with the page's confirmation, shows the run in the console, and ends it there", async () => {
    const plan: BookPlan = {};
    const fetcher = bookServer(plan);
    const store = useAssembleStore();
    const consoleStore = useConsoleStore();
    await store.start(BOOK, { ...OPTIONS, author: "A. Guest" });
    expect(bodyOf(fetcher, "/api/draft/book/assemble")).toEqual({ ...OPTIONS, author: "A. Guest", book: BOOK, confirmed: true });
    expect([store.running, store.starting, store.job!.subject]).toEqual([true, false, BOOK]);
    const [entry] = consoleStore.entries;
    expect(entry).toMatchObject({ title: "draft book assemble", running: true, failed: false });
    expect(entry!.command).toContain("draft book assemble");
    plan.assembly = assembly({ state: "running" }, { units: "ok", registry: "ok", back_matter: "running" });
    plan.job = assembleJob();
    await vi.advanceTimersByTimeAsync(POLL);
    expect(consoleStore.entries[0]!.text).toContain("◉ Registries and back matter");
    plan.job = assembleJob(ENDED);
    await vi.advanceTimersByTimeAsync(POLL);
    expect(consoleStore.entries[0]).toMatchObject({ running: false, failed: false, ended: "Assembly finished." });
  });

  it("shows a run with no command line in the console without one", async () => {
    bookServer({ start: assembleJob({ command: null }) });
    await useAssembleStore().start(BOOK, OPTIONS);
    expect(useConsoleStore().entries[0]!.command).toBeNull();
  });

  it("says how a run that did not finish ended, and a job the server no longer knows as lost", async () => {
    const plan: BookPlan = {};
    bookServer(plan);
    const store = useAssembleStore();
    await store.start(BOOK, OPTIONS);
    plan.job = assembleJob({ ...ENDED, outcome: "stopped", exit_code: -15 });
    await vi.advanceTimersByTimeAsync(POLL);
    expect(useConsoleStore().entries[0]).toMatchObject({ failed: true, ended: "Assembly stopped." });
    await store.start(BOOK, OPTIONS);
    plan.job = null;
    await vi.advanceTimersByTimeAsync(POLL);
    expect(useConsoleStore().entries[1]).toMatchObject({ failed: true, ended: "Assembly lost." });
  });

  it("sends no author when the dialog gave none, and keeps a run it did not start out of the console", async () => {
    const plan: BookPlan = { job: assembleJob() };
    const fetcher = bookServer(plan);
    const store = useAssembleStore();
    await store.attach(BOOK);
    plan.job = assembleJob(ENDED);
    await vi.advanceTimersByTimeAsync(POLL);
    expect(useConsoleStore().entries).toEqual([]);
    await store.start(BOOK, OPTIONS);
    expect(bodyOf(fetcher, "/api/draft/book/assemble")).not.toHaveProperty("author");
  });

  it("reads the lane again when another assembly is already running, and says so", async () => {
    const fetcher = bookServer({ start: 409, job: assembleJob({ subject: "content/drafts/other" }) });
    const store = useAssembleStore();
    await store.start(BOOK, OPTIONS);
    expect(store.notice).toBe("An assembly is already running in this webapp.");
    expect(store.job!.subject).toBe("content/drafts/other");
    expect(useConsoleStore().entries[0]).toMatchObject({ failed: true, title: "draft book assemble" });
    expect(fetcher.mock.calls.map(([path]) => path)).toContain("/api/jobs/current?lane=assemble");
  });

  it("says a refusal that is not a conflict, and does not look for the job", async () => {
    const fetcher = bookServer({ start: 422 });
    vi.spyOn(client, "postJson").mockRejectedValueOnce(new client.Refusal("422", "A body it could not read."));
    const store = useAssembleStore();
    await store.start(BOOK, OPTIONS);
    expect(store.notice).toBe("A body it could not read.");
    expect(fetcher).not.toHaveBeenCalled();
  });

  it("stops the job it follows, and says it is stopping", async () => {
    const fetcher = bookServer({ job: assembleJob() });
    const store = useAssembleStore();
    await store.attach(BOOK);
    await store.stop();
    expect(fetcher.mock.calls.map(([path]) => path)).toContain(`/api/jobs/${JOB_ID}/cancel`);
    expect([store.job!.state, store.stopping]).toEqual(["cancelling", false]);
    await store.stop();
    expect(fetcher.mock.calls.filter(([path]) => String(path).endsWith("/cancel"))).toHaveLength(1);
  });

  it("stops nothing when no job runs", async () => {
    const fetcher = bookServer();
    await useAssembleStore().stop();
    expect(fetcher).not.toHaveBeenCalled();
  });

  it("says why a stop was refused", async () => {
    bookServer({ job: assembleJob() });
    const store = useAssembleStore();
    await store.attach(BOOK);
    vi.spyOn(client, "postJson").mockRejectedValueOnce(new client.Refusal("no answer"));
    await store.stop();
    expect(store.notice).toBe("The webapp could not send that (no answer).");
    expect(store.job!.state).toBe("running");
  });

  it("keeps the status file of the last run until the page asks for the next one's", async () => {
    const plan: BookPlan = { assembly: assembly() };
    bookServer(plan);
    const store = useAssembleStore();
    await store.attach(BOOK);
    expect(store.assembly!.state).toBe("done");
    await store.start(BOOK, OPTIONS);
    expect(store.assembly!.state).toBe("done");
    plan.assembly = assembly({ state: "running", ended: null });
    await vi.advanceTimersByTimeAsync(POLL);
    expect(store.assembly!.state).toBe("running");
  });

  it("reads another book's status file, and shows none of the first book's meanwhile", async () => {
    const plan: BookPlan = { assembly: assembly() };
    bookServer(plan);
    const store = useAssembleStore();
    await store.attach(BOOK);
    plan.assembly = undefined;
    const moving = store.attach("content/drafts/other");
    expect([store.book, store.assembly]).toEqual(["content/drafts/other", null]);
    await moving;
    expect(store.assembly).toBeNull();
  });
});
