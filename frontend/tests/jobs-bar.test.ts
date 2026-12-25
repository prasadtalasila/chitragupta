import { afterEach, beforeEach, describe, expect, it } from "vitest";
import type { Router } from "vue-router";

import { adoptToken } from "@/api/client";
import { emptyView } from "@/jobs/reduce";
import StatusBar from "@/shell/StatusBar.vue";
import { useJobsStore } from "@/stores/jobs";
import { useLayoutStore } from "@/stores/layout";

import { ENDED, job, jobsServer, type JobsPlan, SYNC_KEY } from "./jobs-data";
import { mountWithApp, unmountAll } from "./helpers";
import { button, settle, text } from "./landing-dom";

beforeEach(() => {
  sessionStorage.setItem("chitragupta.token", "t");
  adoptToken(window);
});

afterEach(() => {
  useJobsStore().detach();
  unmountAll();
});

function navigated(router: Router): Promise<void> {
  return new Promise((done) => {
    const stop = router.afterEach(() => {
      stop();
      done();
    });
  });
}

async function bar(plan: JobsPlan = {}) {
  const fetcher = jobsServer(plan);
  const mounted = await mountWithApp(StatusBar, {}, "/");
  await settle();
  return { ...mounted, fetcher, jobs: useJobsStore() };
}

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

  it("says a failure in one word until the page, which its link opens, is visited", async () => {
    const { jobs, router } = await bar();
    jobs.view = emptyView(job({ ...ENDED, outcome: "error" }));
    jobs.seen = false;
    await settle();
    const line = document.querySelector("[data-job-line]") as HTMLAnchorElement;
    expect(line.textContent).toBe("Failed");
    expect(document.querySelector("[data-last-sync]")).not.toBeNull();
    expect(document.querySelector("[data-job-status] progress")).toBeNull();
    const moved = navigated(router);
    line.click();
    await moved;
    await settle();
    expect(router.currentRoute.value.path).toBe("/corpus/sync");
    jobs.show(true);
    await settle();
    expect(document.querySelector("[data-job-line]")).toBeNull();
    expect(text()).not.toMatch(/#\d/);
  });

  it("goes to the page from Sync, with no overlay", async () => {
    const { router } = await bar();
    const moved = navigated(router);
    button("Sync").click();
    await moved;
    await settle();
    expect(router.currentRoute.value.path).toBe("/corpus/sync");
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });

  it("lets the time alone say that a sync went well", async () => {
    const { jobs } = await bar();
    jobs.seen = false;
    jobs.view = emptyView(job({ ...ENDED, outcome: "result", exit_code: 0 }));
    await settle();
    expect(document.querySelector("[data-job-line]")).toBeNull();
    expect(document.querySelector("[data-last-sync]")).not.toBeNull();
  });

  it("keeps the last sync beside a running enrich", async () => {
    const { jobs } = await bar();
    jobs.view = emptyView(job({ verb: "enrich" }));
    await settle();
    expect(document.querySelector("[data-job-line]")?.textContent).toBe("Enriching…");
    expect(document.querySelector("[data-last-sync]")).not.toBeNull();
  });
});
