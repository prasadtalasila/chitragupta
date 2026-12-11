import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import AppShell from "@/shell/AppShell.vue";
import UsageBack from "@/usage/UsageBack.vue";

import { withToken } from "./agent-server";
import { SYNC } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle } from "./landing-dom";

const KEY = "dt-overview/survey";
const USAGE = encodeURIComponent(`paper=${SYNC}&verdict=cited&group=draft&ask=1&step=x`);

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  localStorage.clear();
  withToken();
  observer = stubResizeObserver();
  vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
});

afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

function back(): HTMLAnchorElement | null {
  return document.querySelector<HTMLAnchorElement>("a[data-usage-back]");
}

describe("the way back to a Usage answer", () => {
  it("shows only with a usage query, and leads to the answer's own question", async () => {
    await mountWithApp(UsageBack, {}, `/drafts/${KEY}?key=${SYNC}`);
    expect(back()).toBeNull();
    unmountAll();
    const { router } = await mountWithApp(UsageBack, {}, `/drafts/${KEY}?key=${SYNC}&usage=${USAGE}`);
    expect(back()!.textContent?.trim()).toBe("← Usage results");
    expect(back()!.getAttribute("href")).toBe(`#/corpus/usage?paper=${SYNC}&verdict=cited&group=draft&ask=1`);
    const push = vi.spyOn(router, "push").mockResolvedValue(undefined);
    back()!.click();
    expect(push).toHaveBeenCalledWith({ path: "/corpus/usage", query: { paper: SYNC, verdict: "cited", group: "draft", ask: "1" } });
  });

  it.each([
    ["draft", `/drafts/${KEY}?line=3&key=${SYNC}&usage=${USAGE}`],
    ["dossier", `/drafts/${KEY}/-/dossier/evidence.md?key=${SYNC}&usage=${USAGE}`],
    ["review", `/drafts/${KEY}/-/reviews/support?key=${SYNC}&usage=${USAGE}`],
  ])("is on the %s screen", async (_screen, at) => {
    await mountWithApp(AppShell, {}, at);
    observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
    for (let round = 0; round < 3; round += 1) {
      await vi.dynamicImportSettled();
      await settle();
    }
    expect(back()?.getAttribute("href")).toBe(`#/corpus/usage?paper=${SYNC}&verdict=cited&group=draft&ask=1`);
  });
});
