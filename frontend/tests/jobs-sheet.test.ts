import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { adoptToken } from "@/api/client";
import { emptyView } from "@/jobs/reduce";
import StatusBar from "@/shell/StatusBar.vue";
import { useJobsStore } from "@/stores/jobs";
import { useLayoutStore } from "@/stores/layout";

import { calls, ENDED, enrichResult, ID, job, jobsServer, type JobsPlan, line, OVERVIEW_KEY, refusal, START, SYNC_KEY, syncResult } from "./jobs-data";
import { mountWithApp, unmountAll } from "./helpers";
import { button, expectNoNumberedReference, settle, text } from "./landing-dom";

beforeEach(() => {
  sessionStorage.setItem("chitragupta.token", "t");
  adoptToken(window);
});

afterEach(() => {
  useJobsStore().detach();
  unmountAll();
});

async function bar(plan: JobsPlan = {}) {
  const fetcher = jobsServer(plan);
  const mounted = await mountWithApp(StatusBar, {}, "/");
  await settle();
  return { ...mounted, fetcher, jobs: useJobsStore() };
}

async function opened(plan: JobsPlan = {}) {
  const found = await bar(plan);
  button("Sync").click();
  await vi.dynamicImportSettled();
  await settle();
  return found;
}

function sheet(): HTMLElement {
  return document.querySelector("[data-job-sheet]") as HTMLElement;
}

function box(name: string): HTMLInputElement {
  return sheet().querySelector(`input[name="${name}"]`) as HTMLInputElement;
}

function posted(fetcher: ReturnType<typeof jobsServer>, path: string) {
  return calls(fetcher, path).map(([, init]) => JSON.parse(String((init as RequestInit).body)));
}

async function tick(input: HTMLInputElement) {
  input.click();
  await settle();
}

function startButtons(): HTMLButtonElement[] {
  return [...sheet().querySelectorAll<HTMLButtonElement>("button")].filter((found) => found.textContent?.trim() === "Start");
}

describe("the job sheet", () => {
  it("opens from Sync with both forms, each showing the command it will run", async () => {
    await opened();
    expect(sheet().textContent).toContain("Sync and enrich");
    expect([...sheet().querySelectorAll("[data-command]")].map((found) => found.textContent)).toEqual(["chitragupta corpus sync", "chitragupta enrich"]);
    await tick(box("reparse"));
    expect(sheet().querySelector("[data-sync-form] [data-command]")?.textContent).toBe("chitragupta corpus sync --reparse");
    expectNoNumberedReference();
  });

  it("starts a plain sync at once and shows its progress in the sheet and the bar", async () => {
    const progress = { kind: "progress", done: 1, total: 2, citekey: SYNC_KEY, outcome: "parsed" };
    const { fetcher } = await opened({ streams: [[line(1, START), line(2, { kind: "parsing", count: 2, workers: 1 }), line(3, progress)]] });
    startButtons()[0]!.click();
    await settle();
    expect(posted(fetcher, "/api/corpus/sync")).toEqual([{ reparse: false, remove_stale: false, confirmed: [] }]);
    expect(sheet().querySelector("[data-job-progress]")?.textContent).toContain(`1 of 2: ${SYNC_KEY}`);
    expect(document.querySelector("[data-job-line]")?.textContent).toBe("Syncing 1 of 2");
    expect(document.querySelector("[data-job-status] progress")?.getAttribute("max")).toBe("2");
    expect(document.querySelector('[role="status"]')?.textContent).toBe("Sync started.");
    expect(button("Sync").getAttribute("aria-busy")).toBe("true");
  });

  it.each([
    [["remove_stale"], ["remove_stale"]],
    [["reparse"], ["reparse"]],
    [["reparse", "remove_stale"], ["remove_stale", "reparse"]],
  ])("asks before a sync with %j, and only Confirm sends it, once", async (ticked, sections) => {
    const { fetcher } = await opened();
    for (const name of ticked) await tick(box(name));
    for (const close of ["Cancel", "Escape", "Close"]) {
      startButtons()[0]!.click();
      await settle();
      const dialog = document.querySelector('[role="alertdialog"], [role="dialog"]:not([data-job-sheet])') as HTMLElement;
      expect([...dialog.querySelectorAll("[data-confirm-option]")].map((found) => found.getAttribute("data-confirm-option"))).toEqual(sections);
      expect(document.activeElement?.hasAttribute("data-cancel")).toBe(true);
      if (close === "Escape") document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
      else [...dialog.querySelectorAll("button")].find((found) => found.textContent?.trim() === close)!.click();
      await settle();
      expect(calls(fetcher, "/api/corpus/sync")).toHaveLength(0);
    }
    startButtons()[0]!.click();
    await settle();
    button("Confirm and start").click();
    await settle();
    const body = posted(fetcher, "/api/corpus/sync");
    expect(body).toHaveLength(1);
    expect(body[0].confirmed).toEqual(ticked);
  });

  it.each([
    [null, "Run a sync without this option first to see which papers are stale."],
    [[], "The last sync in this webapp found no stale papers."],
    [[{ citekey: OVERVIEW_KEY, detail: "gone" }], OVERVIEW_KEY],
  ])("lists what the last sync found stale: %j", async (stale, said) => {
    const { jobs } = await opened();
    jobs.lastStale = stale;
    await tick(box("remove_stale"));
    startButtons()[0]!.click();
    await settle();
    expect(document.querySelector('[data-confirm-option="remove_stale"]')?.textContent).toContain(said);
  });

  it("starts an enrich with the stages, the draft and the target chosen", async () => {
    const drafts = { verb: "draft dossier list", command: "c", version: "v", dossiers_dir: "d", relpath: "r", notes: [], dossiers: [
      { name: "survey", draft_missing: false, draft: "content/drafts/dt-overview/survey.md", genre: null, modified: null, folders: [], title: null },
      { name: "gone", draft_missing: true, draft: null, genre: null, modified: null, folders: [], title: null },
    ] };
    const { fetcher } = await opened({ drafts, start: { body: { job: job({ verb: "enrich" }) } } });
    const options = [...sheet().querySelectorAll<HTMLOptionElement>('select[name="for_draft"] option')].map((found) => found.value);
    expect(options).toEqual(["", "content/drafts/dt-overview/survey.md"]);
    await tick(sheet().querySelector<HTMLInputElement>('input[value="seed-topics"]')!);
    const draft = sheet().querySelector<HTMLSelectElement>('select[name="for_draft"]')!;
    draft.value = options[1]!;
    draft.dispatchEvent(new Event("change"));
    const target = sheet().querySelector<HTMLSelectElement>('select[name="target"]')!;
    target.value = "docker";
    target.dispatchEvent(new Event("change"));
    await settle();
    expect(sheet().querySelector("[data-enrich-form] [data-command]")?.textContent).toBe(
      "chitragupta enrich --target docker --stages seed-topics --for-draft content/drafts/dt-overview/survey.md",
    );
    startButtons()[1]!.click();
    await settle();
    expect(posted(fetcher, "/api/enrich")).toEqual([{ target: "docker", stages: ["seed-topics"], for_draft: "content/drafts/dt-overview/survey.md" }]);
  });

  it("closes on Escape and leaves any job running", async () => {
    const { jobs, fetcher } = await opened();
    jobs.view = emptyView(job());
    await settle();
    sheet().dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(jobs.open).toBe(false);
    expect(calls(fetcher, `/api/jobs/${ID}/cancel`)).toHaveLength(0);
  });

  it("offers no draft when the list cannot load", async () => {
    await opened({ drafts: 500 });
    expect([...sheet().querySelectorAll<HTMLOptionElement>('select[name="for_draft"] option')].map((found) => found.value)).toEqual([""]);
  });
});

describe("a running job in the sheet", () => {
  it("shows the stages, notices and counts, and Stop asks the server once", async () => {
    const { fetcher, jobs } = await opened();
    jobs.view = { ...emptyView(job({ verb: "enrich", command: "python -m chitragupta.enrich --json" })), notices: ["a notice"], invalid: 2, missed: 3, stages: [{ name: "docling", status: "running", progress: { done: 1, total: 4, label: SYNC_KEY } }, { name: "embed", status: "ok", progress: null }] };
    await settle();
    for (const words of ["python -m chitragupta.enrich --json", "docling: running", "embed: ok", "a notice", "3 earlier lines are no longer held.", "2 events could not be shown."]) expect(sheet().textContent).toContain(words);
    button("Stop").click();
    await settle();
    expect(calls(fetcher, `/api/jobs/${ID}/cancel`)).toHaveLength(1);
    expect(sheet().textContent).toContain("Stopping. Papers parsed so far are kept.");
    expect(button("Stop").getAttribute("aria-busy")).toBe("true");
    expect(document.querySelector("[data-job-line]")?.textContent).toBe("Stopping…");
  });

  it("counts a serial sync's parsed lines where no progress line comes", async () => {
    const { jobs } = await opened();
    jobs.view = { ...emptyView(job()), parsed: 3 };
    await settle();
    expect(sheet().querySelector("[data-parsed]")?.textContent).toBe("3 parsed so far");
  });

  it("says it is reconnecting, why it stopped trying, and why a start was refused", async () => {
    const { jobs } = await opened();
    jobs.view = emptyView(job({ command: null }));
    jobs.offline = true;
    await settle();
    expect(sheet().textContent).toContain("Reconnecting. The job keeps running on the server.");
    expect(sheet().textContent).toContain("Starting…");
    jobs.problem = "The server no longer knows this job; it may have restarted.";
    jobs.notice = "A sync or enrich is already running in this webapp.";
    await settle();
    expect(sheet().querySelector("[data-job-offline]")).toBeNull();
    expect(sheet().querySelector("[data-job-problem]")?.textContent).toContain("no longer knows");
    expect(sheet().querySelector("[data-job-notice]")?.textContent).toContain("already running");
  });
});

describe("an ended job in the sheet", () => {
  async function ended(overrides: Parameters<typeof job>[0], terminal: unknown, stale: { citekey: string; detail: string }[] = []) {
    const found = await opened();
    found.jobs.view = { ...emptyView(job({ ...ENDED, ...overrides })), terminal: terminal as never, stale };
    await settle();
    return found;
  }

  it("shows a sync's counts, its warnings and the stale keys", async () => {
    const result = syncResult({ timed_out: [SYNC_KEY], low_quality: [OVERVIEW_KEY], notes: ["a note"] });
    await ended({ outcome: "result", exit_code: 0 }, result, [{ citekey: OVERVIEW_KEY, detail: "not in the bib" }]);
    for (const words of ["Parsed 4, skipped 0, failed 1, no PDF 0, stale 1.", `Timed out: ${SYNC_KEY}`, `Lost word boundaries: ${OVERVIEW_KEY}`, "a note", `${OVERVIEW_KEY}: not in the bib`]) expect(sheet().querySelector("[data-job-result]")!.textContent).toContain(words);
  });

  it("shows an enrich's stages", async () => {
    await ended({ verb: "enrich", outcome: "result", exit_code: 0 }, enrichResult());
    expect(sheet().querySelector("[data-result-lines]")?.textContent).toBe("docling: okembed: skippedone note");
    expect(sheet().querySelector("[data-stale]")).toBeNull();
  });

  it.each([
    [{ outcome: "refusal", exit_code: 2 }, refusal("writer_busy", "Another writer holds the lock (pid 7)."), ["Another sync or enrich is running, perhaps in a terminal.", "Another writer holds the lock (pid 7)."]],
    [{ outcome: "refusal", exit_code: 1 }, refusal("no_ledger", "No ledger yet.", 1), ["No ledger yet."]],
    [{ outcome: "interrupted", exit_code: 130 }, { kind: "interrupted", detail: "1/2" }, ["Stopped. Papers parsed before the stop are kept."]],
    [{ outcome: "error", exit_code: 1, stderr_tail: "Traceback" }, { kind: "error", message: "RuntimeError: boom" }, ["RuntimeError: boom", "Traceback"]],
    [{ outcome: "stopped", exit_code: -9, stderr_tail: "killed" }, null, ["The job ended without a result (exit -9).", "killed"]],
  ] as const)("shows %j by its outcome", async (overrides, terminal, said) => {
    await ended(overrides, terminal);
    for (const words of said) expect(sheet().textContent).toContain(words);
    if (overrides.outcome === "refusal" && said.length === 1) expect(sheet().textContent).not.toContain("perhaps in a terminal");
  });

  it("closes, and runs again from the forms until a new job starts", async () => {
    const { jobs } = await ended({ outcome: "result", exit_code: 0 }, syncResult());
    button("Run again").click();
    await settle();
    expect(sheet().querySelector("[data-sync-form]")).not.toBeNull();
    jobs.view = emptyView(job({ id: "fedcba9876543210" }));
    await settle();
    expect(sheet().querySelector("[data-job-progress]")).not.toBeNull();
    jobs.view = emptyView(job({ ...ENDED, id: "fedcba9876543210", outcome: "result" }));
    await settle();
    button("Close").click();
    await settle();
    expect(jobs.open).toBe(false);
  });
});

describe("the job in the status bar", () => {
  it("shows nothing with no job, and Sync is the same element whether a job runs or not", async () => {
    const { jobs } = await bar();
    expect(document.querySelector("[data-job-line]")).toBeNull();
    const idle = button("Sync").outerHTML;
    jobs.view = emptyView(job());
    await settle();
    expect(button("Sync").outerHTML.replace(' aria-busy="true"', "")).toBe(idle);
  });

  it("shortens its words on a narrow screen", async () => {
    const { jobs } = await bar();
    useLayoutStore().setWidth(375);
    jobs.view = { ...emptyView(job()), progress: { done: 120, total: 400, label: SYNC_KEY } };
    await settle();
    expect(document.querySelector("[data-job-line]")?.textContent).toBe("Sync 120/400");
  });

  it("shows the outcome in one word until the sheet is opened from it", async () => {
    const { jobs } = await bar();
    jobs.view = emptyView(job({ ...ENDED, outcome: "error" }));
    jobs.seen = false;
    await settle();
    expect(document.querySelector("[data-job-line]")?.textContent).toBe("Failed");
    expect(document.querySelector("[data-job-status] progress")).toBeNull();
    (document.querySelector("[data-job-line]") as HTMLButtonElement).click();
    await vi.dynamicImportSettled();
    await settle();
    expect(sheet()).not.toBeNull();
    expect(document.querySelector("[data-job-line]")).toBeNull();
    expect(text()).not.toMatch(/#\d/);
  });
});
