import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import CorpusPane from "@/panes/CorpusPane.vue";
import { useCorpusStore } from "@/stores/corpus";

import { type Corpus, pathsOf, serving } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle, stubPage, text } from "./paper-dom";

const LEDGER = "/api/corpus/ledger";

async function pane(corpus: Corpus = {}) {
  const fetcher = serving(corpus);
  vi.stubGlobal("fetch", fetcher);
  const mounted = await mountWithApp(CorpusPane);
  await settle();
  await vi.dynamicImportSettled();
  await settle();
  return { ...mounted, fetcher };
}

function input(): HTMLInputElement {
  return document.querySelector('[role="combobox"]') as HTMLInputElement;
}

function trigger(): HTMLButtonElement {
  return document.querySelector('[aria-label="Show the collections"]') as HTMLButtonElement;
}

function choices(): HTMLElement[] {
  return [...document.querySelectorAll<HTMLElement>('[role="option"][data-slot="combobox-item"]')];
}

async function openList(): Promise<void> {
  trigger().click();
  await settle();
}

function type(text: string): void {
  input().value = text;
  input().dispatchEvent(new Event("input", { bubbles: true }));
}

beforeEach(() => {
  localStorage.clear();
  stubPage();
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(unmountAll);

describe("the collection filter", () => {
  it("offers every collection the core recorded, with its paper count, and asks for the slug chosen", async () => {
    const { fetcher } = await pane();
    expect(input().getAttribute("aria-labelledby")).toBe("corpus-collection-label");
    expect(document.getElementById("corpus-collection-label")?.textContent).toBe("Collection");
    await openList();
    expect(choices().map((c) => c.textContent?.replace(/\s+/g, " ").trim())).toEqual([
      "All collections",
      "Digital Twins 3",
      "Digital Twins / Operations 2",
    ]);
    choices()[2]?.click();
    await settle();
    expect(pathsOf(fetcher).at(-1)).toBe(`${LEDGER}?list=true&collection=twins.operations`);
    expect(input().value).toBe("Digital Twins / Operations");
    expect(document.querySelector("[data-corpus-count]")?.textContent).toBe("2 of 5 papers");
    await openList();
    choices()[0]?.click();
    await settle();
    expect(pathsOf(fetcher).at(-1)).toBe(`${LEDGER}?list=true`);
    expect(input().value).toBe("");
  });

  it("narrows its options as a person types, and says when none matches", async () => {
    await pane();
    await openList();
    type("oper");
    await settle();
    expect(choices().map((c) => c.textContent?.replace(/\s+/g, " ").trim())).toEqual(["Digital Twins / Operations 2"]);
    type("zzz");
    await settle();
    expect(text()).toContain("No collection matches.");
  });

  it("shows a slug it has no display path for as the slug", async () => {
    await pane();
    await useCorpusStore().setCollection("twins.gone");
    await settle();
    expect(input().value).toBe("twins.gone");
  });

  it("asks for the collections again on opening when the first request failed", async () => {
    let asked = 0;
    const fetcher = vi.fn((path: string) => {
      if (path.includes("collections") && (asked += 1) === 1) return Promise.reject(new TypeError("network"));
      return serving()(path);
    });
    vi.stubGlobal("fetch", fetcher);
    await mountWithApp(CorpusPane);
    await settle();
    expect(useCorpusStore().collections).toBeNull();
    await openList();
    expect(pathsOf(fetcher).filter((path) => path.includes("collections"))).toHaveLength(2);
    expect(choices()).toHaveLength(3);
  });

  it("is disabled, with the core's line as its reason, when no collection is recorded", async () => {
    await pane({ entries: [] });
    expect(input()).toBeNull();
    const button = [...document.querySelectorAll("button")].find((b) => b.getAttribute("aria-labelledby") === "corpus-collection-label corpus-collection-none") as HTMLButtonElement;
    expect(button.getAttribute("aria-disabled")).toBe("true");
    expect(document.getElementById("corpus-collection-none")?.textContent).toBe("All collections");
    button.focus();
    await settle();
    expect(document.querySelector('[role="tooltip"]')?.textContent).toBe("No collections recorded.");
  });
});

describe("the page names no issue or pull request", () => {
  it.each([{}, { entries: [] }, { absent: true }, { rows: [] }])("in any text, name or tooltip of the Corpus pane for %o", async (corpus) => {
    await pane(corpus);
    if (input()) await openList();
    for (const element of document.querySelectorAll<HTMLElement>("[aria-disabled]")) element.focus();
    await settle();
    const named = [...document.querySelectorAll("[aria-label], [title]")]
      .map((e) => `${e.getAttribute("aria-label") ?? ""} ${e.getAttribute("title") ?? ""}`)
      .join(" ");
    for (const found of [text(), named]) expect(found).not.toMatch(/#\d|\bissue\b|\bPR\b|pull request/i);
  });
});
