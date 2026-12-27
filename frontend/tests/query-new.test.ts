import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import AppShell from "@/shell/AppShell.vue";

import { answer } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { FACTORY, NO_INDEX, OVERVIEW, PAPERS, passage, queryRun, queryServer, sent, SYNC, WINDOWED, WORDS } from "./query-data";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  localStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "9.0.0", min_passage_chars: 0 });
});

afterEach(unmountAll);

async function rested() {
  await vi.dynamicImportSettled();
  await settle();
}

async function queryAt(at = "/corpus/query?q=stale twin") {
  const mounted = await mountWithApp(AppShell, {}, at);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
  await rested();
  await rested();
  return mounted;
}

function find<T extends HTMLElement>(selector: string): T {
  return document.querySelector<T>(`[data-query-page] ${selector}`)!;
}

function all(selector: string): HTMLElement[] {
  return [...document.querySelectorAll<HTMLElement>(`[data-query-page] ${selector}`)];
}

function words(selector: string): string[] {
  return all(selector).map((found) => found.textContent!.replace(/\s+/g, " ").trim());
}

function type(text: string): void {
  const box = find<HTMLInputElement>("[data-query-box]");
  box.value = text;
  box.dispatchEvent(new Event("input"));
}

async function enter(): Promise<void> {
  find("form").dispatchEvent(new Event("submit", { cancelable: true }));
  await rested();
}

describe("the Query page's New tab", () => {
  it("is the Papers group's second view, with its own heading", async () => {
    queryServer();
    await queryAt("/corpus/query");
    const links = [...document.querySelectorAll('[data-corpus-menu] [data-group="papers"] a [data-view-label]')].map((link) => link.textContent);
    expect(links).toEqual(["Find", "Query", "All papers", "Usage"]);
    expect(document.querySelector("[data-screen-heading]")?.textContent).toBe("Query");
    expect(all("[data-query-paper]")).toHaveLength(0);
    expect(find("[data-query-count]")).toBeNull();
  });

  it("runs on Enter and never while typing", async () => {
    const fetcher = queryServer();
    const { router } = await queryAt("/corpus/query");
    type("stale");
    type("stale  twin ");
    await rested();
    expect(sent(fetcher, "run")).toEqual([]);
    await enter();
    expect(sent(fetcher, "run")).toEqual(["/api/draft/query/run?q=stale+twin"]);
    expect(router.currentRoute.value.query).toEqual({ q: "stale twin" });
    await enter();
    expect(sent(fetcher, "run")).toHaveLength(2);
  });

  it("restores the query and the mode from the address, and Back restores the last one", async () => {
    const fetcher = queryServer();
    const { router } = await queryAt("/corpus/query?q=drift&mode=semantic");
    expect(find<HTMLInputElement>("[data-query-box]").value).toBe("drift");
    expect(find("[role=switch]").getAttribute("aria-checked")).toBe("true");
    type("stale");
    await enter();
    expect(router.currentRoute.value.query).toEqual({ q: "stale", mode: "semantic" });
    router.back();
    await rested();
    await rested();
    expect(find<HTMLInputElement>("[data-query-box]").value).toBe("drift");
    expect(sent(fetcher, "run").at(-1)).toBe("/api/draft/query/run?q=drift&semantic=true");
  });

  it("keeps the result when the page is left and opened again", async () => {
    const fetcher = queryServer();
    const { router } = await queryAt();
    await router.push("/corpus/tokens");
    await rested();
    await router.push("/corpus/query?q=stale twin");
    await rested();
    expect(sent(fetcher, "run")).toHaveLength(1);
    expect(all("[data-query-paper]")).toHaveLength(2);
  });

  it("does not run for another view's address", async () => {
    const fetcher = queryServer();
    const { router } = await queryAt();
    await router.push("/corpus/search?q=other");
    await rested();
    expect(sent(fetcher, "run")).toHaveLength(1);
  });

  it("shows each paper with its passages, pages and marked words", async () => {
    queryServer();
    await queryAt();
    expect(words("[data-query-paper] h3")).toEqual(["State Synchronisation", "Definitions"]);
    expect(words("[data-query-key]")).toEqual([`${SYNC} · 2023`, OVERVIEW]);
    expect(words("[data-query-passage]")).toEqual([1, 2, 3].map((n) => `Passage ${n}: a stale twin drifts. p. ${n}`));
    expect(words("[data-query-passage] mark").slice(0, 2)).toEqual(["stale", "twin"]);
    expect(words("[data-query-count]")).toEqual(["2 papers · ranked by keywords (BM25) · keywords work better than a question"]);
    expect(find<HTMLAnchorElement>("h3 a").getAttribute("href")).toBe(`#/paper/${SYNC}?mark=stale+twin`);
  });

  it.each([
    [false, "1 paper · ranked by meaning"],
    [true, "1 paper · ranked by meaning, then reranked"],
  ])("marks nothing in a semantic result and says how it was ranked", async (reranked, line) => {
    queryServer({ run: () => answer(queryRun({ mode: "semantic", terms: [], reranked, papers: PAPERS.slice(0, 1) })) });
    await queryAt("/corpus/query?q=stale twin&mode=semantic");
    expect(all("mark")).toHaveLength(0);
    expect(words("[data-query-count]")).toEqual([line]);
    expect(find<HTMLAnchorElement>("h3 a").getAttribute("href")).toBe(`#/paper/${SYNC}`);
  });

  it("gives no checkbox to text that cannot be picked, and says why once", async () => {
    const chunk = passage(OVERVIEW, 5, { kind: "chunk", page: null, pickable: false });
    queryServer({ run: () => answer(queryRun({ papers: [WINDOWED, { ...WINDOWED, citekey: SYNC }, { ...PAPERS[1]!, passages: [chunk] }] })) });
    await queryAt();
    expect(all("input[type=checkbox]")).toHaveLength(0);
    expect(words("[data-query-paper] h3")[0]).toBe(FACTORY);
    expect(words("[data-query-unpickable]")).toEqual([
      "These papers have no numbered passages, so their text cannot be picked.",
      "Text without a page could not be matched to a numbered passage, so it cannot be picked.",
    ]);
  });

  it("ticks a passage by its label and counts what is ticked", async () => {
    queryServer();
    await queryAt();
    const boxes = all("input[type=checkbox]") as HTMLInputElement[];
    expect(boxes.map((box) => box.getAttribute("aria-label"))).toEqual([`Tick passage 1, ${SYNC}`, `Tick passage 2, ${SYNC}`, `Tick passage 3, ${OVERVIEW}`]);
    expect(words("[data-query-ticked]")).toEqual(["Tick passages to send them"]);
    boxes[0]!.click();
    await settle();
    expect(words("[data-query-ticked]")).toEqual(["1 passage ticked"]);
    boxes[2]!.click();
    await settle();
    expect(words("[data-query-ticked]")).toEqual(["2 passages ticked"]);
  });

  it("says why nothing was found, and how many papers could not be searched", async () => {
    queryServer({ run: () => answer(queryRun({ papers: [], reason: "The corpus returned nothing for this query.", notes: ["  [note] too short to search on (dropped): x"], unsearched: 2 })) });
    await queryAt();
    expect(words("[data-query-reason]")).toEqual(["The corpus returned nothing for this query."]);
    expect(words("[data-query-note]")).toEqual(["too short to search on (dropped): x", "2 papers could not be searched: their parsed text is missing. Run Maintain › Sync and enrich."]);
    expect(all("[data-query-actions]")).toHaveLength(0);
  });

  it("says one paper could not be searched beside the results", async () => {
    queryServer({ run: () => answer(queryRun({ unsearched: 1 })) });
    await queryAt();
    expect(words("[data-query-note]")).toEqual(["1 paper could not be searched: its parsed text is missing. Run Maintain › Sync and enrich."]);
  });

  it("shows a refusal, and offers to try again when the server is silent", async () => {
    queryServer({ run: () => answer({ refusal: { reason: "not_found", message: NO_INDEX, exit_code: 1 } }, 404) });
    await queryAt();
    expect(words("[role=alert]")).toEqual([NO_INDEX]);
    unmountAll();
    let answers = false;
    const fetcher = queryServer({ run: () => (answers ? answer(queryRun()) : Promise.reject(new TypeError("network"))) });
    await queryAt();
    expect(words("[role=alert]")[0]).toContain("The server is not answering.");
    answers = true;
    find("[role=alert] button").click();
    await rested();
    expect(sent(fetcher, "run")).toHaveLength(2);
    expect(all("[data-query-paper]")).toHaveLength(2);
  });

  it("says it is searching, and that the first semantic search takes longer", async () => {
    queryServer({ run: () => new Promise(() => undefined) });
    await queryAt();
    expect(words("[data-query-busy]")).toEqual(["Searching…"]);
    unmountAll();
    await queryAt("/corpus/query?q=stale&mode=semantic");
    expect(words("[data-query-busy]")).toEqual(["Searching… The first semantic search loads its models and takes about ten seconds."]);
  });
});

describe("the Semantic toggle", () => {
  it("runs the query again in the other mode", async () => {
    const fetcher = queryServer();
    const { router } = await queryAt();
    find("[role=switch]").click();
    await rested();
    expect(router.currentRoute.value.query).toEqual({ q: "stale twin", mode: "semantic" });
    expect(sent(fetcher, "run").at(-1)).toBe("/api/draft/query/run?q=stale+twin&semantic=true");
    find("[role=switch]").click();
    await rested();
    expect(router.currentRoute.value.query).toEqual({ q: "stale twin" });
  });

  it("only sets the mode while the box is empty", async () => {
    const fetcher = queryServer();
    await queryAt("/corpus/query");
    find("[role=switch]").click();
    await rested();
    expect(find("[role=switch]").getAttribute("aria-checked")).toBe("true");
    expect(sent(fetcher, "run")).toEqual([]);
    type("stale");
    await enter();
    expect(sent(fetcher, "run")).toEqual(["/api/draft/query/run?q=stale&semantic=true"]);
  });

  it("is disabled with its reason in words when semantic search is off", async () => {
    queryServer({ state: () => answer({ available: false, reason: NO_INDEX, summary_words: WORDS }) });
    await queryAt();
    const toggle = find<HTMLButtonElement>("[role=switch]");
    expect(toggle.disabled).toBe(true);
    expect(document.getElementById(toggle.getAttribute("aria-describedby")!)?.textContent?.trim()).toBe(NO_INDEX);
  });

  it("can still be turned off when an address turned it on", async () => {
    queryServer({ state: () => answer({ available: false, reason: NO_INDEX, summary_words: WORDS }), run: () => answer({ refusal: { reason: "not_found", message: NO_INDEX, exit_code: 1 } }, 404) });
    await queryAt("/corpus/query?q=stale&mode=semantic");
    expect(find<HTMLButtonElement>("[role=switch]").disabled).toBe(false);
  });
});
