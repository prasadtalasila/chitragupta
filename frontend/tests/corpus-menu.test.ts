import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import * as commands from "@/api/commands";
import { CORPUS_VIEWS, MENU, corpusView, entryOf, viewsOf } from "@/corpus/views";
import { DELAY } from "@/search/schedule";
import AppShell from "@/shell/AppShell.vue";
import { useJobsStore } from "@/stores/jobs";
import { useShellStore } from "@/stores/shell";

import { explorerServer } from "./explorer-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle } from "./paper-dom";

vi.mock("@/api/commands", async (original) => ({ ...(await original<typeof import("@/api/commands")>()), getView: vi.fn() }));

const DOCTOR = { verb: "doctor", command: "python -m chitragupta.doctor --json", version: "9.0.0", notes: [], checks: [] };

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  localStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "9.0.0", min_passage_chars: 0 });
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 1200, height: 600, top: 0, bottom: 600 } as DOMRect);
  vi.mocked(commands.getView).mockResolvedValue(DOCTOR);
});

afterEach(() => {
  useJobsStore().detach();
  unmountAll();
  vi.useRealTimers();
});

async function rested() {
  await vi.advanceTimersByTimeAsync(DELAY);
  await vi.dynamicImportSettled();
  await settle();
}

async function corpusAt(at: string, width = 1440) {
  const mounted = await mountWithApp(AppShell, {}, at);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await rested();
  return mounted;
}

function heading(): string {
  return document.querySelector("[data-screen-heading]")?.textContent ?? "";
}

async function choose(id: string): Promise<void> {
  menuLink(id).click();
  await rested();
}

function menuLink(id: string): HTMLAnchorElement {
  return document.querySelector(`[data-corpus-menu] [data-view-id="${id}"]`) as HTMLAnchorElement;
}

describe("the corpus menu's entries", () => {
  it("gives every entry a different label, each hint as its description, and every view one entry", async () => {
    explorerServer();
    await corpusAt("/corpus/search");
    const labels = [...document.querySelectorAll("[data-corpus-menu] [data-view-label]")].map((found) => found.textContent);
    expect(new Set(labels).size).toBe(MENU.length);
    for (const view of CORPUS_VIEWS) expect(MENU.filter((entry) => entry.views.includes(view.id)).map((entry) => entry.group)).toEqual([view.group]);
    expect(viewsOf(entryOf(corpusView("topics-path")))).toHaveLength(3);
    for (const entry of MENU) {
      const link = menuLink(entry.id);
      const id = link.getAttribute("aria-describedby");
      expect(id ? document.getElementById(id)?.textContent : null).toBe(entry.hint ?? null);
    }
  });

  it("names each link by its label alone, the hint being only its description", async () => {
    explorerServer();
    await corpusAt("/corpus/search");
    for (const entry of MENU.filter((found) => found.hint)) {
      const link = menuLink(entry.id).cloneNode(true) as HTMLElement;
      link.querySelectorAll('[aria-hidden="true"]').forEach((found) => found.remove());
      expect(link.textContent?.trim()).toBe(entry.label);
    }
  });

  it("carries only the query the next view reads", async () => {
    explorerServer();
    const { router } = await corpusAt("/corpus/topics/graph?pin=x&q=twin&sel=a");
    await choose("search");
    expect(router.currentRoute.value.query).toEqual({});
    await router.push("/corpus/search?q=twin&in=title&status=parsed&sel=a");
    await rested();
    await choose("ledger");
    expect(router.currentRoute.value.query).toEqual({ status: "parsed", sel: "a" });
    useShellStore().lastView.topics = "topics-graph";
    await router.push("/corpus/topics/disagreements?pin=x&groups=3&ask=grid");
    await rested();
    await choose("topics");
    expect(router.currentRoute.value.path).toBe("/corpus/topics/graph");
    expect(router.currentRoute.value.query).toEqual({ pin: "x", groups: "3" });
  });

  it("opens the view last used under an entry, and the table before any", async () => {
    explorerServer();
    const { router } = await corpusAt("/corpus/topics/graph");
    expect(heading()).toBe("Topics");
    for (const id of ["search", "topics"]) await choose(id);
    expect(router.currentRoute.value.path).toBe("/corpus/topics/graph");
    expect(useShellStore().lastView).toMatchObject({ topics: "topics-graph", search: "search" });
    useShellStore().lastView = {};
    for (const id of ["search", "citations"]) await choose(id);
    expect(router.currentRoute.value.path).toBe("/corpus/citations/table");
  });
});
