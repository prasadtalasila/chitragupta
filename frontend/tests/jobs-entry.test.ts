import { flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { adoptToken } from "@/api/client";
import { useConsoleStore } from "@/stores/console";
import { useJobsStore } from "@/stores/jobs";
import { useLedgerTitlesStore } from "@/stores/ledgerTitles";
import { useOutcomeStore } from "@/stores/outcome";
import { useStepsStore } from "@/stores/steps";

import { answer, ledgerAnswer, OVERVIEW, ROWS } from "./corpus-data";
import { ENDED, job, jobsServer, line, runner, START } from "./jobs-data";
import { DRAFT, stepsAnswer } from "./steps-data";

const SYNC_BODY = { reparse: false, remove_stale: false, confirmed: [] };

beforeEach(() => {
  setActivePinia(createPinia());
  sessionStorage.setItem("chitragupta.token", "t");
  adoptToken(window);
});

afterEach(() => useJobsStore().detach());

async function settled() {
  for (let round = 0; round < 5; round += 1) await flushPromises();
}

describe("a job's console entry", () => {
  it("names no command when the job's command is empty", async () => {
    jobsServer({ start: { body: { job: job({ command: "" }) } }, streams: [[]] });
    await useJobsStore().start("corpus sync", SYNC_BODY);
    await settled();
    expect(useConsoleStore().last?.command).toBeNull();
    expect(useConsoleStore().last?.title).toBe("corpus sync");
  });

  it("stops running, with the reason, once its stream is lost for good", async () => {
    jobsServer({ streams: [[line(1, START)], 404] });
    const jobs = useJobsStore();
    await jobs.start("corpus sync", SYNC_BODY);
    await settled();
    await jobs.attach();
    await settled();
    expect(jobs.problem).toBe("The server no longer knows this job; it may have restarted.");
    expect(useConsoleStore().last).toMatchObject({ running: false, failed: true, ended: "Sync lost: The server no longer knows this job; it may have restarted." });
    expect(jobs.entry).toBeNull();
  });
});

describe("the ledger's titles after a job", () => {
  it("reads the titles again when a job ends, once they were read, and not before", async () => {
    let rows = ROWS.filter((row) => row.citekey !== OVERVIEW);
    const served = jobsServer({ streams: [[line(1, START), runner({ kind: "job", job: job({ ...ENDED, outcome: "result", exit_code: 0 }) })]] });
    const inner = served.getMockImplementation()!;
    const fetcher = vi.fn((path: string, init?: RequestInit) => (path.startsWith("/api/corpus/ledger") ? answer(ledgerAnswer(path, { rows })) : inner(path, init)));
    vi.stubGlobal("fetch", fetcher);
    const ledger = useLedgerTitlesStore();
    await ledger.load();
    expect(ledger.keys?.has(OVERVIEW)).toBe(false);
    rows = [...ROWS];
    await useJobsStore().start("corpus sync", SYNC_BODY);
    await settled();
    expect(ledger.keys?.has(OVERVIEW)).toBe(true);
    expect(ledger.titles[OVERVIEW]).toBe(ROWS.find((row) => row.citekey === OVERVIEW)!.title);
    setActivePinia(createPinia());
    fetcher.mockClear();
    useJobsStore().ended(job({ ...ENDED, outcome: "result" }));
    expect(fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/corpus/ledger"))).toHaveLength(0);
  });
});

describe("the steps after a job", () => {
  it("reads again the steps of every draft already read, whose gate the job may have changed, and asks for no other", async () => {
    const fetcher = vi.fn((path: string) => answer(path.startsWith("/api/draft/dossier/status?") ? stepsAnswer() : ledgerAnswer(path)));
    vi.stubGlobal("fetch", fetcher);
    useJobsStore().ended(job({ ...ENDED, outcome: "result" }));
    expect(fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/dossier/status?"))).toHaveLength(0);
    await useStepsStore().refresh(DRAFT);
    fetcher.mockClear();
    useJobsStore().ended(job({ ...ENDED, outcome: "result" }));
    await vi.waitFor(() => expect(fetcher.mock.calls.map(([path]) => String(path))).toEqual([`/api/draft/dossier/status?draft=${encodeURIComponent(DRAFT)}&steps=true`]));
  });

  it("drops every draft's last result, which the corpus it was about may have outdated", () => {
    vi.stubGlobal("fetch", vi.fn((path: string) => answer(ledgerAnswer(path))));
    const outcomes = useOutcomeStore();
    outcomes.say(DRAFT, { state: "ok", text: "All 4 citations are in your corpus.", expect: "e", entry: null, unknown: [] });
    useJobsStore().ended(job({ ...ENDED, outcome: "result" }));
    expect(outcomes.last).toEqual({});
  });
});
