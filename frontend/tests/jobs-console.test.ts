import { flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { adoptToken } from "@/api/client";
import { useConsoleStore } from "@/stores/console";
import { useJobsStore } from "@/stores/jobs";

import { ENDED, job, jobsServer, line, runner, START, syncResult } from "./jobs-data";

const END = runner({ kind: "job", job: job({ ...ENDED, outcome: "result", exit_code: 0 }) });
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

describe("the console", () => {
  it("keeps a started job in one entry, its lines updating it and its end said once", async () => {
    jobsServer({ streams: [[line(1, START), line(2, { kind: "notice", channel: "report", text: "n" }), line(3, syncResult()), END]] });
    await useJobsStore().start("corpus sync", SYNC_BODY);
    await settled();
    const entries = useConsoleStore().entries;
    expect(entries).toHaveLength(1);
    expect(entries[0]).toMatchObject({ command: "chitragupta corpus sync", running: false, failed: false, ended: "Sync ended: Synced." });
    expect(entries[0]!.text.split("\n").slice(0, 2)).toEqual(["n", "Bib file: papers/bibliography.bib"]);
    expect(useJobsStore().entry).toBeNull();
  });

  it("marks a refused job failed, and names a job with no command yet by its verb", async () => {
    const enrichEnd = runner({ kind: "job", job: job({ ...ENDED, verb: "enrich", command: null, outcome: "refusal", exit_code: 1 }) });
    jobsServer({ start: { body: { job: job({ verb: "enrich", command: null }) } }, streams: [[enrichEnd]] });
    await useJobsStore().start("enrich", { target: "host" });
    await settled();
    expect(useConsoleStore().last).toMatchObject({ command: null, title: "enrich", failed: true, ended: "Enrich ended: Refused." });
  });

  it("logs a refused start, and adds nothing for a job a reload finds", async () => {
    jobsServer({ start: { body: { refusal: { reason: "conflict", message: "A sync or enrich is already running in this webapp.", exit_code: 1 } }, status: 409 }, current: job(), streams: [[line(1, START), END]] });
    await useJobsStore().start("corpus sync", SYNC_BODY);
    await settled();
    expect(useConsoleStore().entries.map((entry) => [entry.title, entry.text, entry.failed])).toEqual([["corpus sync", "A sync or enrich is already running in this webapp.", true]]);
  });
});
