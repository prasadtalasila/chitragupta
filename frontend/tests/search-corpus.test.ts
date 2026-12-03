import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import CorpusPane from "@/panes/CorpusPane.vue";
import { DELAY } from "@/search/schedule";
import { useCorpusStore } from "@/stores/corpus";
import { useSearchStore } from "@/stores/search";

import { answer, type Corpus, HITS, pathsOf, searchAnswer, serving, SYNC } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle, stubPage, text } from "./paper-dom";

const SEARCH = "/api/draft/retrieve/search";

async function pane(corpus: Corpus = { hits: { synchronisation: HITS } }) {
  const fetcher = serving(corpus);
  vi.stubGlobal("fetch", fetcher);
  const mounted = await mountWithApp(CorpusPane);
  await settle();
  await vi.dynamicImportSettled();
  await settle();
  return { ...mounted, fetcher };
}

async function search(query: string) {
  useSearchStore().type(query);
  await vi.advanceTimersByTimeAsync(DELAY);
  await settle();
}

function options(): HTMLElement[] {
  return [...document.querySelectorAll<HTMLElement>('[role="listbox"] [role="option"]')];
}

function listbox(): HTMLElement {
  return document.querySelector('[role="listbox"]') as HTMLElement;
}

function count(): string | null | undefined {
  return document.querySelector("[data-corpus-count]")?.textContent;
}

function buttonNamed(name: string): HTMLButtonElement | undefined {
  return [...document.querySelectorAll<HTMLButtonElement>("button")].find((b) => b.textContent?.trim() === name);
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  localStorage.clear();
  stubPage();
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  unmountAll();
  vi.useRealTimers();
});

describe("the Corpus pane while a search is active", () => {
  it("lists the hits in rank order, with their snippets and years, and counts them", async () => {
    await pane();
    await search("synchronisation");
    expect(options().map((o) => o.querySelector("p")?.textContent)).toEqual(HITS.map((hit) => hit.text));
    expect(options()[0]?.textContent?.replace(/\s+/g, " ").trim()).toBe(
      `State Synchronisation Strategies for Operational Digital Twins ${SYNC} 2023 ${HITS[0]?.text}`,
    );
    expect(options()[0]?.querySelector("[data-status]")).toBeNull();
    expect(count()).toBe("2 papers match");
  });

  it("shows the core's notes and the papers ranked on their title alone", async () => {
    const notes = ["  [note] too short to search on (dropped): a"];
    await pane();
    vi.stubGlobal("fetch", vi.fn(() => answer(searchAnswer("a synchronisation", HITS, { notes, missing_parsed: 2 }))));
    await search("a synchronisation");
    const status = document.querySelector('[role="status"]')?.textContent?.replace(/\s+/g, " ");
    expect(status).toContain("[note] too short to search on (dropped): a");
    expect(status).toContain("2 parsed papers have no text on disk and were ranked on their title alone.");
  });

  it("says no paper matches, with the query, and shows no list", async () => {
    await pane();
    await search("zebra");
    expect(text()).toContain("No paper matches “zebra”.");
    expect(listbox()).toBeNull();
    expect(count()).toBe("0 papers match");
  });

  it("dims the list it shows while a request runs", async () => {
    await pane();
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
    await search("synchronisation");
    expect(options()).toHaveLength(5);
    expect(listbox().getAttribute("aria-busy")).toBe("true");
    expect(listbox().classList).toContain("opacity-60");
    expect(count()).toBe("5 papers");
  });

  it("shows a refused search's words, and Try again searches again", async () => {
    await pane();
    const refusal = { verb: "draft retrieve search", command: "c", version: "v", notes: [], refusal: { reason: "stale_ledger", message: "The ledger needs a sync.", exit_code: 1 } };
    vi.stubGlobal("fetch", vi.fn(() => answer(refusal, 409)));
    await search("synchronisation");
    expect(text()).toContain("The ledger needs a sync.");
    expect(listbox()).toBeNull();
    const fetcher = serving({ hits: { synchronisation: HITS } });
    vi.stubGlobal("fetch", fetcher);
    buttonNamed("Try again")?.click();
    await vi.advanceTimersByTimeAsync(DELAY);
    await settle();
    expect(pathsOf(fetcher)).toEqual([`${SEARCH}?q=synchronisation&k=3&chars=300`]);
    expect(options()).toHaveLength(2);
  });

  it("disables the status filter on Parsed, saying why, and gives it back when the search clears", async () => {
    await pane();
    await search("synchronisation");
    expect(document.querySelector("select")).toBeNull();
    const parsed = [...document.querySelectorAll("button")].find((b) => b.getAttribute("aria-labelledby") === "corpus-status-label corpus-status-parsed") as HTMLButtonElement;
    expect(parsed.getAttribute("aria-disabled")).toBe("true");
    expect(document.getElementById("corpus-status-label")?.textContent).toBe("Status");
    expect(parsed.textContent?.trim()).toBe("Parsed");
    parsed.focus();
    await settle();
    expect(document.querySelector('[role="tooltip"]')?.textContent).toBe("Search covers parsed papers only");
    useSearchStore().clear();
    await settle();
    expect(document.querySelector("select")).not.toBeNull();
  });

  it("searches the chosen collection again when the collection changes", async () => {
    const { fetcher } = await pane();
    await search("synchronisation");
    document.querySelector<HTMLButtonElement>('[aria-label="Show the collections"]')?.click();
    await settle();
    document.querySelectorAll<HTMLElement>('[data-slot="combobox-item"]')[1]?.click();
    await vi.advanceTimersByTimeAsync(DELAY);
    await settle();
    expect(pathsOf(fetcher).filter((path) => path.startsWith(SEARCH)).at(-1)).toBe(`${SEARCH}?q=synchronisation&k=3&chars=300&collection=twins`);
  });

  it("puts back the five rows, their scroll and their active row when the search clears", async () => {
    await pane();
    const scroller = listbox().parentElement as HTMLElement;
    useCorpusStore().activate(3);
    scroller.scrollTop = 120;
    scroller.dispatchEvent(new Event("scroll"));
    await search("synchronisation");
    expect(options()).toHaveLength(2);
    expect((listbox().parentElement as HTMLElement).scrollTop).toBe(0);
    expect(listbox().getAttribute("aria-activedescendant")).toBe("corpus-row-0");
    useSearchStore().clear();
    await settle();
    expect(options()).toHaveLength(5);
    expect((listbox().parentElement as HTMLElement).scrollTop).toBe(120);
    expect(listbox().getAttribute("aria-activedescendant")).toBe("corpus-row-3");
    expect(count()).toBe("5 papers");
  });
});
