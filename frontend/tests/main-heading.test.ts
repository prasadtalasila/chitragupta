import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import AppShell from "@/shell/AppShell.vue";

import { mountWithApp, OUTLINE, stubResizeObserver, unmountAll } from "./helpers";

const OVERVIEW = "sample_dt_overview_2024";

let observer: ReturnType<typeof stubResizeObserver>;

async function settle(): Promise<void> {
  await flushPromises();
  await nextTick();
  await new Promise((done) => requestAnimationFrame(done));
  await flushPromises();
}

async function shellAt(width: number, at: string): Promise<void> {
  await mountWithApp(AppShell, {}, at);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await settle();
}

beforeEach(() => {
  localStorage.clear();
  observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
});

afterEach(unmountAll);

describe("the main heading", () => {
  it.each(["/", "/corpus", `/paper/${OVERVIEW}`, OUTLINE])("makes the screen's own heading on %s the one main heading, larger than the other panes'", async (path) => {
    await shellAt(1440, path);
    const titles = [...document.querySelectorAll('[id$="-pane-title"]')];
    const lead = titles.filter((found) => found.matches("h1[data-screen-heading]"));
    expect(lead).toHaveLength(1);
    expect(lead[0]!.classList).toContain("text-lg");
    const others = titles.filter((found) => found !== lead[0]);
    expect(others.length).toBeGreaterThan(0);
    expect(others.every((found) => found.matches("h2.text-sm:not([data-screen-heading])"))).toBe(true);
  });
});
