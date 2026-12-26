import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import * as commands from "@/api/commands";
import { CORPUS_VIEWS, MENU, corpusView, entryOf, keptQuery, viewsOf } from "@/corpus/views";
import { DELAY } from "@/search/schedule";
import AppShell from "@/shell/AppShell.vue";
import { useConsoleStore } from "@/stores/console";
import { useJobsStore } from "@/stores/jobs";
import { useShellStore } from "@/stores/shell";

import { asked, explorerServer } from "./explorer-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { calls, jobsServer } from "./jobs-data";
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

function menuLink(id: string): HTMLAnchorElement {
  return document.querySelector(`[data-corpus-menu] [data-view-id="${id}"]`) as HTMLAnchorElement;
}

async function choose(id: string): Promise<void> {
  menuLink(id).click();
  await rested();
}

function current(): string[] {
  return [...document.querySelectorAll('[data-corpus-menu] [aria-current="page"]')].map((found) => found.getAttribute("data-view-id") as string);
}

function heading(): string {
  return document.querySelector("[data-screen-heading]")?.textContent ?? "";
}

function button(name: string, root: ParentNode = document): HTMLButtonElement {
  return [...root.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent?.trim() === name) as HTMLButtonElement;
}

describe("the corpus menu", () => {
  it("lists every view under its group, marks the open one, and has no Registry", async () => {
    explorerServer();
    await corpusAt("/corpus/search");
    const groups = [...document.querySelectorAll("[data-corpus-menu] section")].map((section) => [
      section.querySelector("h3")?.textContent,
      [...section.querySelectorAll("a [data-view-label]")].map((label) => label.textContent),
    ]);
    expect(groups).toEqual([
      ["Papers", ["Find", "Query", "All papers", "Usage"]],
      ["Topics", ["Topics", "Disagreements"]],
      ["Citations", ["Citations"]],
      ["Maintain", ["Sync and enrich", "Discover"]],
      ["Project", ["Tokens", "Doctor"]],
    ]);
    expect(document.querySelector("[data-corpus-menu]")?.tagName).toBe("NAV");
    expect(current()).toEqual(["search"]);
    expect(document.querySelector("[data-corpus-menu]")?.textContent).not.toContain("Registry");
  });

  it("goes through every view from the menu, each with its own heading", async () => {
    explorerServer();
    const { router } = await corpusAt("/corpus/search");
    for (const view of CORPUS_VIEWS) {
      useShellStore().lastView[entryOf(view).id] = view.id;
      await rested();
      await choose(entryOf(view).id);
      expect(router.currentRoute.value.path).toBe(view.path);
      expect(current()).toEqual([entryOf(view).id]);
      expect(heading()).toBe(entryOf(view).label);
    }
  });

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

  it("keeps the papers' filters between Ledger and Find, the query only in Find, and nothing across groups", () => {
    const [ledger, search, table, graph, sync] = ["ledger", "search", "topics-table", "topics-graph", "sync"].map(corpusView) as [never, never, never, never, never];
    const query = { q: "twin", in: "title", status: "parsed", pane: "agent", pin: "x", ask: "grid" };
    expect(keptQuery(search, ledger, query)).toEqual({ status: "parsed" });
    expect(keptQuery(ledger, search, query)).toEqual({ q: "twin", in: "title", status: "parsed" });
    expect(keptQuery(table, graph, query)).toEqual({ q: "twin", pin: "x" });
    expect(keptQuery(search, table, query)).toEqual({});
    expect(keptQuery(sync, sync, query)).toEqual({});
    const settings = { filter: ["a:b", "c:d"], find: "twin", sort: "year", desc: "1", sel: "W1000000001" };
    const [cited, drawn] = [corpusView("citations-table"), corpusView("citations-graph")];
    expect(keptQuery(cited, drawn, { ...settings, q: "x", pane: "agent" })).toEqual(settings);
    expect(keptQuery(drawn, ledger, settings)).toEqual({});
    expect(keptQuery(ledger, cited, settings)).toEqual({});
    expect(corpusView("nothing").id).toBe("search");
  });

  it("opens one group's views in a sheet from its icon on a medium screen, and closes it on a choice", async () => {
    explorerServer();
    const { router } = await corpusAt("/corpus/search", 1024);
    const icons = document.querySelector('nav[aria-label="Corpus, icons"]') as HTMLElement;
    expect([...icons.querySelectorAll("[data-group-icon]")].map((found) => found.getAttribute("aria-label"))).toEqual(["Papers", "Topics", "Citations", "Maintain", "Project"]);
    expect(icons.querySelector('[aria-current="true"]')?.getAttribute("data-group-icon")).toBe("papers");
    (icons.querySelector('[data-group-icon="project"]') as HTMLElement).click();
    await settle();
    expect(useShellStore().corpusDrawerOpen).toBe(true);
    const sheet = document.querySelector('[role="dialog"]') as HTMLElement;
    expect([...sheet.querySelectorAll("[data-corpus-menu] a")].map((found) => found.textContent)).toEqual(["Tokens", "Doctor"]);
    (sheet.querySelector('[data-view-id="doctor"]') as HTMLElement).click();
    await rested();
    expect(router.currentRoute.value.path).toBe("/corpus/doctor");
    expect(useShellStore().corpusDrawerOpen).toBe(false);
    useShellStore().corpusDrawerOpen = true;
    await settle();
    expect(document.querySelectorAll('[role="dialog"] [data-corpus-menu] a')).toHaveLength(MENU.length);
  });
});

describe("the views' addresses", () => {
  it("are what they were before the menu changed", () => {
    expect(Object.fromEntries(CORPUS_VIEWS.map((view) => [view.id, view.path]))).toEqual({
      search: "/corpus/search",
      query: "/corpus/query",
      ledger: "/corpus/ledger",
      usage: "/corpus/usage",
      "topics-table": "/corpus/topics/table",
      "topics-graph": "/corpus/topics/graph",
      "topics-path": "/corpus/topics/path",
      "topics-disagreements": "/corpus/topics/disagreements",
      "citations-table": "/corpus/citations/table",
      "citations-graph": "/corpus/citations/graph",
      sync: "/corpus/sync",
      discover: "/corpus/discover",
      tokens: "/corpus/tokens",
      doctor: "/corpus/doctor",
    });
  });
});

describe("the old links", () => {
  it.each([
    ["/corpus?q=twin&sel=x", "/corpus/search?q=twin&sel=x"],
    ["/topics?pin=a&groups=2", "/corpus/topics/table?pin=a&groups=2"],
    ["/topics/graph?pin=a", "/corpus/topics/graph?pin=a"],
    ["/commands/doctor", "/corpus/doctor"],
    ["/commands/review/coverage?draft=x", "/"],
    ["/commands", "/"],
    ["/nowhere", "/"],
  ])("send %s to %s", async (from, to) => {
    explorerServer();
    const { router } = await corpusAt(from);
    expect(router.currentRoute.value.fullPath).toBe(to);
  });
});

describe("Papers › Ledger", () => {
  it("lists every paper with filters and no search box, and keeps its own path on a change", async () => {
    const fetcher = explorerServer();
    const { router } = await corpusAt("/corpus/ledger?q=twin&sort=match");
    expect(document.querySelector('input[aria-label="Find papers"]')).toBeNull();
    expect(document.querySelector('[aria-label="Search in"]')).toBeNull();
    expect(document.querySelector('[role="group"][aria-label="Filter all papers"]')).not.toBeNull();
    expect(asked(fetcher, "/api/corpus/ledger?list")).toEqual(["/api/corpus/ledger?list=true&sort=citekey"]);
    const status = document.querySelector('[aria-label="Filter all papers"] select') as HTMLSelectElement;
    status.value = "parsed";
    status.dispatchEvent(new Event("change"));
    await rested();
    expect(router.currentRoute.value.fullPath).toBe("/corpus/ledger?status=parsed");
    expect(asked(fetcher, "/api/corpus/ledger?list").at(-1)).toBe("/api/corpus/ledger?list=true&status=parsed&sort=citekey");
  });
});

describe("Maintain", () => {
  it("starts a sync from Sync and enrich, its options in words, and shows its progress there", async () => {
    const fetcher = jobsServer();
    await corpusAt("/corpus/sync");
    const view = document.querySelector('[data-pane="view"]') as HTMLElement;
    expect(view.querySelector("[data-sync-form]")).not.toBeNull();
    expect(view.querySelector("[data-enrich-form]")).not.toBeNull();
    expect(view.textContent).toContain("Re-parse every PDF");
    expect(view.textContent).not.toContain("--");
    button("Start sync", view).click();
    await rested();
    expect(calls(fetcher, "/api/corpus/sync")).toHaveLength(1);
    expect(view.querySelector("[data-job-progress]")).not.toBeNull();
  });

  it("sends the old Enrich address to the page, which offers its stages and target in words", async () => {
    jobsServer({ drafts: 500 });
    const { router } = await corpusAt("/corpus/enrich");
    expect(router.currentRoute.value.path).toBe("/corpus/sync");
    const view = document.querySelector('[data-pane="view"]') as HTMLElement;
    expect(view.querySelector("[data-sync-form]")).not.toBeNull();
    expect([...view.querySelectorAll('select[name="target"] option')].map((found) => found.textContent)).toEqual(["On this machine", "In Docker"]);
    expect(view.textContent).toContain("Join seed and emergent topics");
  });

  it("offers Discover's read and its write as two commands", async () => {
    explorerServer();
    await corpusAt("/corpus/discover");
    expect([...document.querySelectorAll('[data-pane="view"] [data-run]')].map((found) => found.textContent)).toEqual(["Ask", "Write the overview"]);
  });
});

describe("Papers › Usage", () => {
  it("shows its own form, not the generic runs view", async () => {
    explorerServer();
    await corpusAt("/corpus/usage");
    const view = document.querySelector('[data-pane="view"]') as HTMLElement;
    expect(view.querySelector("[data-usage-form]")).not.toBeNull();
    expect(view.querySelector("[data-run-form]")).toBeNull();
    expect(heading()).toContain("Usage");
  });
});

describe("Project › Doctor", () => {
  it("checks the toolchain and sends the answer to the console", async () => {
    explorerServer();
    await corpusAt("/corpus/doctor");
    const form = document.querySelector('[data-pane="view"] [data-run-form]') as HTMLElement;
    expect(form.getAttribute("data-for")).toBe("GET /api/doctor");
    button("Check the toolchain", form).click();
    await rested();
    expect(commands.getView).toHaveBeenCalledWith(expect.objectContaining({ path: "/api/doctor" }), {});
    expect(useConsoleStore().last!.command).toBe("chitragupta doctor");
  });
});
