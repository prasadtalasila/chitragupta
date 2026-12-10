import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { DELAY } from "@/search/schedule";
import TopBar from "@/shell/TopBar.vue";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";
import { useSearchStore } from "@/stores/search";
import { useShellStore } from "@/stores/shell";

import { HITS, pathsOf, serving } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle, stubPage } from "./paper-dom";

const SEARCH = "/api/draft/retrieve/search";

function box(): HTMLInputElement | null {
  return document.querySelector("[data-search-box]");
}

function button(name: string): HTMLButtonElement | undefined {
  return [...document.querySelectorAll("button")].find((b) => b.getAttribute("aria-label") === name);
}

async function bar(width = 1440) {
  const fetcher = serving({ hits: { synchronisation: HITS } });
  vi.stubGlobal("fetch", fetcher);
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  const mounted = await mountWithApp(TopBar);
  useLayoutStore().setWidth(width);
  await settle();
  return { ...mounted, fetcher };
}

function typeInto(text: string): void {
  const input = box() as HTMLInputElement;
  input.value = text;
  input.dispatchEvent(new Event("input", { bubbles: true }));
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

describe("the search box", () => {
  it("sits in a search landmark after the project, with its shortcut", async () => {
    await bar();
    const landmark = document.querySelector('[role="search"]') as HTMLElement;
    expect(landmark.contains(box())).toBe(true);
    expect(box()?.type).toBe("search");
    expect(box()?.getAttribute("aria-label")).toBe("Search the corpus");
    expect(box()?.getAttribute("aria-keyshortcuts")).toBe("Control+K");
    expect(landmark.querySelector("kbd")?.textContent).toBe("Ctrl K");
    await vi.dynamicImportSettled();
    await settle();
    const header = (document.querySelector("header") as HTMLElement).textContent as string;
    expect(header.indexOf("demo")).toBeLessThan(header.indexOf("Ctrl K"));
  });

  it("shows Cmd's sign on macOS", async () => {
    vi.spyOn(navigator, "platform", "get").mockReturnValue("MacIntel");
    await bar();
    expect(box()?.getAttribute("aria-keyshortcuts")).toBe("Meta+K");
    expect(document.querySelector('[role="search"] kbd')?.textContent).toBe("⌘ K");
  });

  it("searches what is typed, busy while the request runs, and hides the hint while it holds text", async () => {
    const { fetcher } = await bar();
    typeInto("synchronisation");
    await settle();
    expect(useSearchStore().query).toBe("synchronisation");
    expect(document.querySelector('[role="search"] kbd')).toBeNull();
    let release: (value: unknown) => void = () => undefined;
    vi.stubGlobal("fetch", vi.fn((path: string) => (path.startsWith(SEARCH) ? new Promise((done) => (release = done)) : fetcher(path))));
    await vi.advanceTimersByTimeAsync(DELAY);
    await settle();
    expect(box()?.getAttribute("aria-busy")).toBe("true");
    release({ ok: true, status: 200, json: () => fetcher(`${SEARCH}?q=synchronisation`).then((r) => r.json()) });
    await settle();
    expect(box()?.hasAttribute("aria-busy")).toBe(false);
    expect(useSearchStore().count).toBe("2 papers match");
  });

  it("says search needs the server while it is not answering, and searches again when it answers", async () => {
    await bar();
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("network"))));
    typeInto("synchronisation");
    await vi.advanceTimersByTimeAsync(DELAY);
    await settle();
    const note = document.getElementById(box()?.getAttribute("aria-describedby") as string);
    expect(note?.textContent).toBe("Search needs the server");
    const fetcher = serving({ hits: { synchronisation: HITS } });
    vi.stubGlobal("fetch", fetcher);
    useConnectionStore().link = "offline";
    await settle();
    useConnectionStore().link = "connected";
    await vi.advanceTimersByTimeAsync(DELAY);
    await settle();
    expect(pathsOf(fetcher)).toEqual(["/api/corpus/ledger", `${SEARCH}?q=synchronisation&k=3&chars=300`]);
    expect(box()?.hasAttribute("aria-describedby")).toBe(false);
  });

  it("says search needs the server when the connection is down, before any search", async () => {
    await bar();
    useConnectionStore().link = "offline";
    await settle();
    expect(document.querySelector('[role="search"]')?.textContent).toContain("Search needs the server");
    useConnectionStore().link = "connected";
    await settle();
    expect(useSearchStore().state).toBe("idle");
  });
});

function corpus(): HTMLAnchorElement {
  return document.querySelector('header [role="search"] a[aria-label="Open the corpus"]') as HTMLAnchorElement;
}

describe("the corpus button in the search box", () => {
  it.each([
    [1440, "Corpus"],
    [1024, ""],
  ])("at %ipx reads %j, with the same accessible name, after the input and right of the shortcut hint", async (width, label) => {
    await bar(width);
    expect(corpus().textContent?.trim()).toBe(label);
    expect(corpus().querySelector("svg")).not.toBeNull();
    expect(box()!.compareDocumentPosition(corpus()) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    const hint = document.querySelector('header [role="search"] kbd') as HTMLElement;
    expect(hint.compareDocumentPosition(corpus()) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("is an icon below 900px once the box is open", async () => {
    await bar(375);
    button("Search")!.click();
    await settle();
    expect(corpus().textContent?.trim()).toBe("");
    expect(corpus().getAttribute("aria-label")).toBe("Open the corpus");
    expect(corpus().classList.contains("size-11")).toBe(true);
    expect(box()!.classList.contains("pe-24")).toBe(false);
    expect(box()!.classList.contains("pe-36")).toBe(false);
  });

  it.each([
    ["", "#/corpus/ledger"],
    ["   ", "#/corpus/ledger"],
    ["step size", "#/corpus/search?q=step+size"],
  ])("goes to the corpus for %j at %s", async (text, href) => {
    await bar();
    typeInto(text);
    await settle();
    expect(corpus().getAttribute("href")).toBe(href);
  });
});

describe("the search box on a narrow screen", () => {
  it("is a button that expands the box over the top bar and focuses it", async () => {
    await bar(375);
    expect(box()).toBeNull();
    button("Search")?.click();
    await settle();
    expect(useShellStore().searchOpen).toBe(true);
    expect(document.activeElement).toBe(box());
    expect(document.querySelector('[role="search"] kbd')).toBeNull();
  });

  it("folds away when focus leaves it empty, and stays while it holds a search", async () => {
    await bar(375);
    button("Search")?.click();
    await settle();
    typeInto("synchronisation");
    (box() as HTMLInputElement).dispatchEvent(new FocusEvent("focusout", { bubbles: true }));
    await settle();
    expect(box()).not.toBeNull();
    typeInto("");
    (box() as HTMLInputElement).dispatchEvent(new FocusEvent("focusout", { bubbles: true, relatedTarget: button("Close search") }));
    await settle();
    expect(box()).not.toBeNull();
    (box() as HTMLInputElement).dispatchEvent(new FocusEvent("focusout", { bubbles: true }));
    await settle();
    expect(box()).toBeNull();
  });

  it("closes with its button, clearing the search", async () => {
    await bar(375);
    button("Search")?.click();
    await settle();
    typeInto("synchronisation");
    button("Close search")?.click();
    await settle();
    expect([useSearchStore().active, useShellStore().searchOpen, box()]).toEqual([false, false, null]);
  });
});
