import { mount } from "@vue/test-utils";
import { defineComponent, h } from "vue";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import CorpusRow from "@/corpus/CorpusRow.vue";
import { fromHit } from "@/corpus/rows";
import CorpusPane from "@/panes/CorpusPane.vue";
import { useOutlinePaper } from "@/steps/useOutlinePaper";
import { useConnectionStore } from "@/stores/connection";
import { useCorpusStore } from "@/stores/corpus";

import { type Corpus, FACTORY, INTEROP, OVERVIEW, pathsOf, ROWS, serving } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { key, settle, stubPage, text } from "./paper-dom";

const LEDGER = "/api/corpus/ledger";

const OutlineCorpus = defineComponent({
  setup() {
    const { paper, openPaper } = useOutlinePaper();
    return () => h(CorpusPane, { openPaper, openKey: paper.value });
  },
});

async function pane(corpus: Corpus = {}) {
  const fetcher = serving(corpus);
  vi.stubGlobal("fetch", fetcher);
  const mounted = await mountWithApp(OutlineCorpus);
  await settle();
  await vi.dynamicImportSettled();
  await settle();
  return { ...mounted, fetcher };
}

function listbox(): HTMLElement {
  return document.querySelector('[role="listbox"]') as HTMLElement;
}

function options(): HTMLElement[] {
  return [...document.querySelectorAll<HTMLElement>('[role="option"]')];
}

function select(): HTMLSelectElement {
  return document.querySelector("select") as HTMLSelectElement;
}

function buttonNamed(name: string): HTMLButtonElement | undefined {
  return [...document.querySelectorAll<HTMLButtonElement>("button")].find((b) => b.textContent?.trim() === name);
}

beforeEach(() => {
  localStorage.clear();
  stubPage();
});

afterEach(unmountAll);

describe("the Corpus pane's list", () => {
  it("lists every row with its title, key, year and status, and counts them", async () => {
    const { fetcher } = await pane();
    expect(pathsOf(fetcher)).toEqual([LEDGER, `${LEDGER}?list=true`, `${LEDGER}?collections=true`]);
    expect(options()).toHaveLength(5);
    expect(options()[0]?.textContent?.replace(/\s+/g, " ").trim()).toBe(
      `Digital Twins: Definitions, Distinctions, and a Short Taxonomy ${OVERVIEW} 2024 Parsed`,
    );
    expect(options()[4]?.querySelector("[data-status]")?.textContent).toBe("Parse failed");
    expect(document.querySelector("[data-corpus-count]")?.textContent).toBe("5 papers");
    expect(listbox().getAttribute("aria-label")).toBe("Papers");
    expect(options().map((o) => [o.getAttribute("aria-posinset"), o.getAttribute("aria-setsize")])[4]).toEqual(["5", "5"]);
  });

  it("shows the citekey alone for a row with no title", async () => {
    await pane();
    expect(options()[2]?.textContent?.replace(/\s+/g, " ").trim()).toBe(`${FACTORY} 2022 Parsed`);
  });

  it("moves the active row with the arrows, Home and End, and opens nothing", async () => {
    const { router } = await pane();
    listbox().focus();
    for (const [pressed, landed] of [["ArrowDown", 1], ["End", 4], ["ArrowDown", 4], ["Home", 0], ["ArrowUp", 0], ["ArrowDown", 1]] as const) {
      expect(key(listbox(), { key: pressed }).defaultPrevented).toBe(true);
      await settle();
      expect(listbox().getAttribute("aria-activedescendant")).toBe(`corpus-row-${landed}`);
      expect(options()[landed]?.getAttribute("aria-selected")).toBe("true");
    }
    expect(options().filter((o) => o.getAttribute("aria-selected") === "true")).toHaveLength(1);
    expect(router.currentRoute.value.query.paper).toBeUndefined();
  });

  it("leaves other keys and modified keys alone", async () => {
    await pane();
    expect(key(listbox(), { key: "x" }).defaultPrevented).toBe(false);
    expect(key(listbox(), { key: "ArrowDown", altKey: true }).defaultPrevented).toBe(false);
    expect(key(listbox(), { key: "Enter", ctrlKey: true }).defaultPrevented).toBe(false);
  });

  it("opens the active row's paper with Enter and a clicked row's with a click, keeping the pane query", async () => {
    const { router } = await pane();
    await router.replace({ path: router.currentRoute.value.path, query: { step: "outline", pane: "corpus" } });
    key(listbox(), { key: "ArrowDown" });
    key(listbox(), { key: "Enter" });
    await settle();
    expect(router.currentRoute.value.query).toEqual({ step: "outline", pane: "corpus", paper: "sample_dt_sync_2023" });
    expect(options()[1]?.getAttribute("aria-current")).toBe("true");
    options()[4]?.click();
    await settle();
    expect(router.currentRoute.value.query.paper).toBe(INTEROP);
    expect(listbox().getAttribute("aria-activedescendant")).toBe("corpus-row-4");
    expect(options().filter((o) => o.hasAttribute("aria-current"))).toEqual([options()[4]]);
  });

  it("keeps the active row rendered after End on five thousand rows", async () => {
    vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(40);
    const many = Array.from({ length: 5000 }, (_, index) => ROWS[index % 5] as (typeof ROWS)[number]);
    await pane({ rows: many });
    expect(options().length).toBeLessThan(100);
    key(listbox(), { key: "End" });
    await settle();
    const id = listbox().getAttribute("aria-activedescendant") as string;
    expect(id).toBe("corpus-row-4999");
    expect(document.getElementById(id)?.getAttribute("aria-posinset")).toBe("5000");
  });

  it("remembers where the list was scrolled", async () => {
    await pane();
    const scroller = listbox().parentElement as HTMLElement;
    scroller.scrollTop = 240;
    scroller.dispatchEvent(new Event("scroll"));
    expect(useCorpusStore().scrollTop).toBe(240);
  });
});

describe("a row", () => {
  it("shows a search hit's snippet, clamped, and no status, and its title or key", () => {
    const hit = { citekey: OVERVIEW, title: null, score: 2, text: "State is pushed on every change.", page: 3, passage_index: null };
    const row = mount(CorpusRow, { props: { row: fromHit(hit), active: false, open: false } });
    expect(row.find("p").text()).toBe("State is pushed on every change.");
    expect(row.find("p").classes()).toContain("line-clamp-3");
    expect(row.find("[data-status]").exists()).toBe(false);
    expect(row.text().replace(/\s+/g, " ")).toBe(`${OVERVIEW} State is pushed on every change.`);
  });
});

describe("the filters", () => {
  it("offers each status the summary counts, and asks the server for the one chosen", async () => {
    const { fetcher } = await pane();
    expect([...select().options].map((o) => o.textContent?.trim())).toEqual(["All (5)", "Parsed (3)", "Not yet parsed (1)", "Parse failed (1)"]);
    select().value = "parsed";
    select().dispatchEvent(new Event("change"));
    await settle();
    expect(pathsOf(fetcher).at(-1)).toBe(`${LEDGER}?list=true&status=parsed`);
    expect(document.querySelector("[data-corpus-count]")?.textContent).toBe("3 of 5 papers");
    select().value = "";
    select().dispatchEvent(new Event("change"));
    await settle();
    expect(pathsOf(fetcher).at(-1)).toBe(`${LEDGER}?list=true`);
  });

  it("says a filter left nothing, and clears both filters on request", async () => {
    const { fetcher } = await pane();
    select().value = "parse_failed";
    select().dispatchEvent(new Event("change"));
    await settle();
    await useCorpusStore().setCollection("twins");
    await settle();
    expect(text()).toContain("No paper in this collection.");
    buttonNamed("Clear filters")?.click();
    await settle();
    expect(pathsOf(fetcher).at(-1)).toBe(`${LEDGER}?list=true`);
    expect(options()).toHaveLength(5);
    await useCorpusStore().setStatus("no_pdf");
    await settle();
    expect(text()).toContain("No paper with this status.");
  });
});

describe("the Corpus pane's states", () => {
  it("says it is loading while nothing has come", async () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
    await mountWithApp(OutlineCorpus);
    await settle();
    expect(text()).toContain("Loading the corpus…");
    expect(document.querySelector('[aria-busy="true"]')).not.toBeNull();
    expect(listbox()).toBeNull();
  });

  it("shows the core's own words when there is no ledger", async () => {
    await pane({ absent: true });
    expect(text()).toContain("No ledger at content/ledger.sqlite yet. Run `python -m chitragupta.corpus sync` first.");
    expect(select()).toBeNull();
  });

  it("says an empty ledger has no papers, with the CLI's sync command", async () => {
    await pane({ rows: [] });
    expect(text()).toContain("The ledger has no papers yet.");
    expect(text()).toContain("Run python -m chitragupta.corpus sync to populate it from your bib file.");
  });

  it("shows a refusal's words, and Try again loads the list", async () => {
    const body = { verb: "corpus ledger", command: "c", version: "v", notes: [], refusal: { reason: "unreadable_ledger", message: "the ledger cannot be read", exit_code: 3 } };
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve({ ok: false, status: 503, json: () => Promise.resolve(body) })));
    await mountWithApp(OutlineCorpus);
    await settle();
    expect(text()).toContain("the ledger cannot be read");
    vi.stubGlobal("fetch", serving());
    buttonNamed("Try again")?.click();
    await settle();
    expect(options()).toHaveLength(5);
  });

  it("says it cannot load while the server is not answering, and loads when the server answers again", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.reject(new TypeError("network"))));
    await mountWithApp(OutlineCorpus);
    await settle();
    expect(text()).toContain("The corpus cannot load while the server is not answering.");
    expect(buttonNamed("Try again")).toBeDefined();
    vi.stubGlobal("fetch", serving());
    useConnectionStore().link = "offline";
    await settle();
    useConnectionStore().link = "connected";
    await settle();
    expect(options()).toHaveLength(5);
  });

  it("keeps a list loaded earlier, and says so, while the server is not answering", async () => {
    await pane();
    useConnectionStore().link = "offline";
    await settle();
    expect(text()).toContain("The server is not answering; this list was loaded earlier.");
    expect(options()).toHaveLength(5);
    useConnectionStore().link = "connected";
    await settle();
    expect(text()).not.toContain("loaded earlier");
  });

  it("loads once however often the pane mounts", async () => {
    const { fetcher, wrapper, pinia, router } = await pane();
    wrapper.unmount();
    mount(CorpusPane, { global: { plugins: [pinia, router] } }).unmount();
    expect(fetcher).toHaveBeenCalledTimes(3);
  });
});
