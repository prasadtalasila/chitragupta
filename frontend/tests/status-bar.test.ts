import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { summary } from "./corpus-data";
import { OUTLINE, unmountAll, stubResizeObserver } from "./helpers";
import { ABSENT, DRIFT, driftAnswer, SYNC } from "./landing-data";
import { button, expectNoNumberedReference, landingAt, settle, stubLanding } from "./landing-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(unmountAll);

function landing(width = 1440, plan: Parameters<typeof landingAt>[2] = {}) {
  return landingAt(observer, width, plan);
}

describe("the status bar", () => {
  it("shows the last sync, the drifted dossiers, Health and Sync along the bottom", async () => {
    await landing();
    const bar = document.querySelector("[data-status-bar]") as HTMLElement;
    expect(bar.closest("main")).toBeNull();
    expect(bar.querySelector("[data-last-sync]")?.textContent).toMatch(/^Last sync at \d{1,2} \w+ \d{4}, \d\d:\d\d$/);
    expect(bar.querySelector("[data-drifted]")?.textContent).toBe("2 dossiers drifted");
    expect(button("Sync").getAttribute("aria-disabled")).toBeNull();
    expect(button("Sync").dataset.action).toBe("sync");
    expect(bar.querySelector("[data-job-slot]")).not.toBeNull();
    button("Sync").focus();
    await settle();
    expect(document.querySelector('[role="tooltip"]')).toBeNull();
  });

  it.each([
    [{ ledger: "never" }, "Checking the corpus…"],
    [{ ledger: 500 }, "The list could not load (500: boom)."],
    [{ ledger: "offline" }, "The server is not answering"],
    [{ ledger: ABSENT }, ABSENT.message],
    [{ ledger: { ...summary(), last_synced: null } }, "Never synced"],
  ])("says %j as %s", async (plan, said) => {
    await landing(1440, plan);
    expect(document.querySelector("[data-last-sync]")?.textContent).toBe(said);
    expectNoNumberedReference();
  });

  it("hides the drift count at zero", async () => {
    await landing(1440, { drift: driftAnswer([DRIFT[0]!]) });
    expect(document.querySelector("[data-drifted]")).toBeNull();
  });

  it("sits above the tabs below 900px", async () => {
    await landing(375);
    const bar = document.querySelector("[data-status-bar]") as HTMLElement;
    expect(bar.nextElementSibling?.getAttribute("role")).toBe("tablist");
    expect(document.querySelectorAll("[data-status-bar]")).toHaveLength(1);
  });

  it("opens Health with the ledger's totals, its counts and failures, and each drift's findings", async () => {
    await landing();
    button("Health").click();
    await vi.dynamicImportSettled();
    await settle();
    const sheet = document.querySelector('[role="dialog"]') as HTMLElement;
    expect(sheet.textContent).toContain("Corpus health");
    expect(sheet.textContent).toContain("5 papers, last synced 2d ago");
    expect(sheet.textContent).toContain("Parse failed: 1");
    expect(sheet.textContent).toContain("Failures: 0 to fix, 0 retried on the next sync");
    expect(sheet.textContent).toContain(`Missing: ${SYNC} (1. One)`);
    expect(sheet.textContent).toContain("Renamed: sample_dt_overview_2024 to sample_dt_overview_2024");
    expect(sheet.textContent).toContain("Unresolved collection: twins");
    expect(sheet.textContent).toContain("Candidate: sample_dt_overview_2024, Digital Twins");
    expect(sheet.textContent).toContain(`Candidate: ${SYNC}`);
    expectNoNumberedReference();
    button("Close").click();
    await settle();
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });

  it.each([
    [{ ledger: ABSENT, drift: driftAnswer([]) }, ["No ledger at", "No dossiers yet."]],
    [{ ledger: 500, drift: 500 }, ["The list could not load (500: boom)."]],
    [{ ledger: "never", drift: "never" }, ["Checking the corpus…", "Checking every dossier for drift…"]],
  ])("shows Health's own states for %j", async (plan, said) => {
    await landing(1440, plan);
    button("Health").click();
    await vi.dynamicImportSettled();
    await settle();
    for (const words of said) expect(document.querySelector('[role="dialog"]')?.textContent).toContain(words);
  });

  it("checks the toolchain from Health on Corpus › Doctor, closing the sheet", async () => {
    const { router } = await landing();
    button("Health").click();
    await vi.dynamicImportSettled();
    await settle();
    const check = [...document.querySelectorAll<HTMLAnchorElement>('[role="dialog"] a')].find((found) => found.textContent === "Check the toolchain")!;
    expect(check.getAttribute("href")).toBe("#/corpus/doctor");
    check.click();
    await vi.dynamicImportSettled();
    await settle();
    expect(router.currentRoute.value.path).toBe("/corpus/doctor");
    expect(document.querySelector('[role="dialog"]')).toBeNull();
  });

  it("is on every screen", async () => {
    const { router } = await landing();
    for (const path of ["/corpus", `/paper/${SYNC}`, OUTLINE]) {
      await router.push(path);
      await vi.dynamicImportSettled();
      await settle();
      expect(document.querySelectorAll("[data-status-bar]")).toHaveLength(1);
    }
  });

  it("asks again when the landing is visited again", async () => {
    const { router, fetcher } = await landing();
    await router.push("/corpus");
    await settle();
    const before = fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/dossier/status")).length;
    await router.push("/");
    await settle();
    expect(fetcher.mock.calls.filter(([path]) => String(path).startsWith("/api/draft/dossier/status")).length).toBe(before + 1);
  });
});

