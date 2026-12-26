import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { DELAY } from "@/search/schedule";
import AppShell from "@/shell/AppShell.vue";
import { type Screen, SCREENS, tabOf } from "@/shell/screens";

import { answer } from "./corpus-data";
import { mountWithApp, OUTLINE, stubResizeObserver, unmountAll } from "./helpers";
import { key, settle, stubPage } from "./paper-dom";
import { queryServer, savedList, savedRow } from "./query-data";

const ROW = savedRow("20261223-stale-state-0a1b2c", { query: "Stale state", saved_at: "2026-12-23T10:00:00+01:00" });

function box(): HTMLInputElement | null {
  return document.querySelector("[data-search-box]");
}

function button(name: string): HTMLButtonElement | undefined {
  return [...document.querySelectorAll("button")].find((b) => b.getAttribute("aria-label") === name);
}

function radio(name: string): HTMLButtonElement {
  return [...document.querySelectorAll<HTMLButtonElement>('[role="search"] [role="radio"]')].find((found) => found.textContent?.trim() === name)!;
}

function options(): string[] {
  return [...document.querySelectorAll('#quick-find [role="option"]')].map((found) => found.textContent!.replace(/\s+/g, " ").trim());
}

async function typeInto(text: string): Promise<void> {
  const input = box() as HTMLInputElement;
  input.focus();
  input.value = text;
  input.dispatchEvent(new Event("input", { bubbles: true }));
  await settle();
}

async function rested(): Promise<void> {
  await vi.advanceTimersByTimeAsync(DELAY);
  await vi.dynamicImportSettled();
  await settle();
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  localStorage.clear();
  stubPage();
});

afterEach(() => {
  unmountAll();
  vi.useRealTimers();
});

const PHONE_SCREENS: Readonly<Record<Screen, string>> = {
  landing: "/",
  corpus: "/corpus/search",
  reader: "/paper/sample_dt_overview_2024",
  draft: OUTLINE,
  book: "/book/content/drafts/twin-basics",
  dossier: "/drafts/notes/-/dossier",
  review: "/drafts/notes/-/reviews",
  activity: "/activity",
};
const EACH_SCREEN = Object.entries(PHONE_SCREENS) as [Screen, string][];

const boxes = () => document.querySelectorAll('[data-search-box], form[aria-label="Find a paper"]').length;
const toggle = () => button("Search")!;
const lead = () => document.querySelector("[data-screen-heading]")!.closest("[data-pane]")!;

async function framed(): Promise<void> {
  await settle();
  await new Promise((done) => requestAnimationFrame(done));
  await settle();
}

async function shellAt(width: number, at: string) {
  const observer = stubResizeObserver();
  const fetcher = queryServer({ list: () => answer(savedList([ROW])) });
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  const mounted = await mountWithApp(AppShell, {}, at);
  const resize = async (to: number) => {
    observer.resize(document.querySelector("body [data-tier]") as HTMLElement, to);
    await framed();
  };
  await resize(width);
  await framed();
  return { ...mounted, fetcher, resize };
}

async function press(found: HTMLElement): Promise<void> {
  found.focus();
  found.click();
  await framed();
}

describe("the search bar in the page, below 900px", () => {
  it.each(EACH_SCREEN)("opens under the heading of %s, with one box and the icon saying so", async (screen, at) => {
    await shellAt(390, at);
    const home = screen === "landing";
    expect([boxes(), toggle().getAttribute("aria-pressed")]).toEqual([home ? 1 : 0, String(home)]);
    if (!home) await press(toggle());
    expect([boxes(), toggle().getAttribute("aria-pressed"), document.querySelector("header [data-search-box]")]).toEqual([1, "true", null]);
    expect(lead().querySelector("[data-pane-body]")!.previousElementSibling!.contains(box())).toBe(true);
    expect(document.querySelector("[data-screen-heading]")!.compareDocumentPosition(box()!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("leaves the focus alone when Home opens with it", async () => {
    const { router } = await shellAt(390, "/activity");
    expect(document.activeElement).toBe(document.body);
    await router.push("/");
    await vi.waitFor(() => expect(boxes()).toBe(1));
    await framed();
    expect(document.activeElement).toBe(document.querySelector("[data-screen-heading]"));
  });

  it("closes on the next screen, not on a new query of the same one", async () => {
    const { router } = await shellAt(390, "/");
    await router.replace("/?genre=tutorial");
    await framed();
    expect(boxes()).toBe(1);
    await router.push("/activity");
    await framed();
    expect(boxes()).toBe(0);
    await router.push("/");
    await framed();
    expect(boxes()).toBe(1);
  });

  it("is shown and hidden by the icon, which keeps its name, the caret and the text", async () => {
    await shellAt(390, "/activity");
    await press(toggle());
    expect([document.activeElement, toggle().getAttribute("aria-pressed")]).toEqual([box(), "true"]);
    await typeInto("synchronisation");
    toggle().click();
    await framed();
    expect([boxes(), toggle().getAttribute("aria-pressed"), document.activeElement]).toEqual([0, "false", toggle()]);
    await press(toggle());
    expect([box()!.value, document.activeElement]).toEqual(["synchronisation", box()]);
  });

  it("stays when the focus leaves it, empty or not, and only its suggestions go", async () => {
    await shellAt(390, "/");
    await typeInto("stale");
    radio("Query").click();
    await rested();
    expect(options()).toHaveLength(2);
    box()!.blur();
    await settle();
    expect([boxes(), options()]).toEqual([1, []]);
    await typeInto("");
    box()!.blur();
    await settle();
    expect(boxes()).toBe(1);
  });

  it("offers Find and Query in words, with no shortcut hint, and the suggestions of each", async () => {
    const { router } = await shellAt(390, "/");
    expect([radio("Find").textContent?.trim(), radio("Query").textContent?.trim(), document.querySelector('[role="search"] kbd')]).toEqual(["Find", "Query", null]);
    radio("Query").click();
    await typeInto("stale");
    await rested();
    expect(options()).toEqual(["Query the papers for stale Enter ↵", "Stale state 23 Dec 2026"]);
    document.getElementById("quick-option-0")!.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true }));
    await vi.waitFor(() => expect(router.currentRoute.value.fullPath).toBe("/corpus/query?q=stale"));
    await framed();
    expect(boxes()).toBe(0);
  });

  it.each(EACH_SCREEN)("brings the main pane of %s forward from the Agent tab, by the icon and by Ctrl+K", async (screen, at) => {
    const { router } = await shellAt(390, at);
    const away = async () => {
      await router.replace({ path: router.currentRoute.value.path, query: { ...router.currentRoute.value.query, pane: "agent" } });
      await framed();
      expect([lead().closest("[hidden]"), toggle().getAttribute("aria-pressed")]).toEqual([expect.anything(), "false"]);
    };
    const there = () => {
      expect(router.currentRoute.value.query.pane).toBe(tabOf(SCREENS[screen].flex, screen));
      expect([lead().closest("[hidden]"), document.activeElement, toggle().getAttribute("aria-pressed")]).toEqual([null, box(), "true"]);
    };
    await away();
    await press(toggle());
    there();
    await away();
    expect(key(document.body, { key: "k", ctrlKey: true }).defaultPrevented).toBe(true);
    await framed();
    there();
  });

  it("changes no tab when the icon hides it", async () => {
    const { router } = await shellAt(390, "/");
    const before = router.currentRoute.value.fullPath;
    await press(toggle());
    expect([boxes(), router.currentRoute.value.fullPath]).toEqual([0, before]);
  });

  it("goes back to the icon on Esc in the empty box, and stays", async () => {
    await shellAt(390, "/activity");
    await press(toggle());
    expect(key(box()!, { key: "Escape" }).defaultPrevented).toBe(true);
    expect([document.activeElement, boxes()]).toEqual([toggle(), 1]);
  });

  it("goes to the heading on Esc when the focus came from nowhere", async () => {
    await shellAt(390, "/");
    box()!.focus();
    key(box()!, { key: "Escape" });
    expect([document.activeElement, boxes()]).toEqual([document.querySelector("[data-screen-heading]"), 1]);
  });

  it("does not leave the paper on Esc from its switch", async () => {
    const { router } = await shellAt(390, PHONE_SCREENS.reader);
    await press(toggle());
    radio("Find").focus();
    expect(key(radio("Find"), { key: "Escape" }).defaultPrevented).toBe(false);
    expect(router.currentRoute.value.name).toBe("paper");
  });

  it("never draws two boxes while the window changes tier with it open, and keeps the caret and the text", async () => {
    const { resize } = await shellAt(390, "/");
    await typeInto("stale");
    for (const width of [1024, 390, 1440, 899, 900]) {
      await resize(width);
      expect({ width, boxes: boxes(), inTheBar: Boolean(document.querySelector("header [data-search-box]")) }).toEqual({ width, boxes: 1, inTheBar: width >= 900 });
      expect([box()!.value, document.activeElement]).toEqual(["stale", box()]);
    }
  });

  it("opens with the caret where a wider window's box had it, and stays closed otherwise", async () => {
    const { resize } = await shellAt(1440, "/activity");
    await resize(390);
    expect(boxes()).toBe(0);
    await resize(1440);
    box()!.focus();
    await resize(390);
    expect([boxes(), document.activeElement]).toEqual([1, box()]);
  });
});
