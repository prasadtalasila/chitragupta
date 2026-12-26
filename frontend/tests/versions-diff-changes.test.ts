import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import { useShellStore } from "@/stores/shell";

import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { CONFIRMED } from "./steps-data";
import { calls } from "./steps-dom";
import { versionEntry, versions } from "./versions-data";
import { DIFF, REDLINE, REPORT, MADE, CHANGES, NONE, FIRST, LIST, find, diff, card, heading, pdf, download, body, at, press, held, agentWrote } from "./versions-diff-dom";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
});

afterEach(() => {
  unmountAll();
});

describe("a diff while something else happens", () => {
  it("shows that the PDF is being made, with the report readable and the other writes waiting", async () => {
    const { fetcher } = await at(observer);
    await press(diff());
    const release = held(fetcher, REDLINE);
    pdf().click();
    await nextTick();
    expect([pdf().textContent, pdf().getAttribute("aria-busy"), pdf().disabled]).toEqual(["Making the PDF…", "true", false]);
    expect(body()).toContain("changed: 2. Two");
    expect([diff().getAttribute("aria-disabled"), diff("002").getAttribute("aria-disabled")]).toEqual(["true", null]);
    expect([diff("002").disabled, find("[data-versions-snapshot]").disabled, find("[data-change-close]").disabled]).toEqual([true, true, false]);
    pdf().click();
    diff().click();
    await vi.waitFor(() => expect(calls(fetcher, REDLINE)).toBe(1));
    expect(calls(fetcher, DIFF)).toBe(2);
    find("[data-change-close]").click();
    await settle();
    expect([card(), document.activeElement]).toEqual([null, diff()]);
    release();
    await settle();
    expect([card(), diff("002").disabled, useShellStore().said]).toEqual([null, false, ""]);
    expect(diff().hasAttribute("aria-disabled")).toBe(false);
  });

  it("shows the report the PDF was made with, when the draft changed after the first", async () => {
    const { plan } = await at(observer);
    await press(diff());
    plan.outputs![REPORT] = CHANGES.replace("2. Two", "3. Three");
    await press(pdf());
    expect(body()).toContain("changed: 3. Three");
  });

  it("offers no PDF when nothing is left to redline by the time it is asked for", async () => {
    const { plan } = await at(observer);
    await press(diff());
    plan.outputs![REPORT] = NONE;
    plan.writes = { [REDLINE]: { status: 200, body: { ...MADE, has_changes: false, redline: null } } };
    await press(pdf());
    expect(body()).toContain("No changes.");
    expect([pdf(), download()]).toEqual([null, null]);
    expect(document.activeElement).toBe(heading());
  });

  it("reads the changes afresh when the same version is compared again", async () => {
    const { plan } = await at(observer);
    await press(diff());
    await press(pdf());
    plan.outputs![REPORT] = CHANGES.replace("2. Two", "3. Three");
    await press(diff());
    expect(body()).toContain("changed: 3. Three");
    expect([pdf().textContent, document.activeElement]).toEqual(["Make the PDF", heading()]);
  });

  it("closes the report when a write may have changed the draft or the versions", async () => {
    await at(observer, { writes: { "/api/confirm": { status: 200, body: CONFIRMED } } });
    await press(diff());
    const back = find(`[data-version="${FIRST}"] [data-version-rollback]`);
    back.focus();
    back.click();
    await vi.waitFor(() => expect(find("[data-confirm-go]:not([disabled])")).not.toBeNull(), { timeout: 2000 });
    expect(card()).not.toBeNull();
    find("[data-confirm-go]").click();
    await vi.waitFor(() => expect(find("[data-versions]").hasAttribute("aria-busy")).toBe(false));
    await settle();
    expect(card()).toBeNull();
    expect(document.activeElement).toBe(back);
  });

  it("closes the report and reads the list again when the agent changes the draft", async () => {
    const { plan } = await at(observer);
    await press(diff());
    plan.versions = versions([...LIST, versionEntry(7)]);
    agentWrote();
    await settle();
    expect(card()).toBeNull();
    expect(document.activeElement).toBe(diff());
    expect(find('[data-version="007"]')).not.toBeNull();
  });

  it("leaves focus alone when the report closed was not being read", async () => {
    await at(observer);
    await press(diff());
    find("[data-versions-declare]").focus();
    agentWrote();
    await settle();
    expect([card(), document.activeElement]).toEqual([null, find("[data-versions-declare]")]);
  });

  it("compares again when the draft changed while a diff ran", async () => {
    const { fetcher } = await at(observer);
    const release = held(fetcher, DIFF);
    diff().click();
    await vi.waitFor(() => expect(calls(fetcher, DIFF)).toBe(1));
    agentWrote();
    await settle();
    release();
    await vi.waitFor(() => expect(calls(fetcher, DIFF)).toBe(2));
    expect(card()).toBeNull();
    release();
    await vi.waitFor(() => expect(card()).not.toBeNull());
  });

  it("leaves focus where the person moved it while the diff ran", async () => {
    const { fetcher } = await at(observer);
    const release = held(fetcher, DIFF);
    diff().focus();
    diff().click();
    await vi.waitFor(() => expect(calls(fetcher, DIFF)).toBe(1));
    const elsewhere = find("[data-versions-declare]");
    elsewhere.focus();
    release();
    await vi.waitFor(() => expect(card()).not.toBeNull());
    await settle();
    expect(document.activeElement).toBe(elsewhere);
  });

  it("moves focus from the report being replaced to the new one's heading", async () => {
    const { fetcher } = await at(observer);
    await press(diff());
    const release = held(fetcher, DIFF);
    diff("002").focus();
    diff("002").click();
    await vi.waitFor(() => expect(calls(fetcher, DIFF)).toBe(2));
    find("[data-change-close]").focus();
    release();
    await vi.waitFor(() => expect(heading().textContent).toContain("002"));
    await settle();
    expect(document.activeElement).toBe(heading());
  });

  it("does not compare again once the person has left the step", async () => {
    const { fetcher, router } = await at(observer);
    const release = held(fetcher, DIFF);
    diff().click();
    await vi.waitFor(() => expect(calls(fetcher, DIFF)).toBe(1));
    agentWrote();
    await settle();
    await router.push({ query: { step: "tokens" } });
    await settle();
    release();
    await settle();
    expect(calls(fetcher, DIFF)).toBe(1);
  });
});
