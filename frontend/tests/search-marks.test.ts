import { createPinia, setActivePinia } from "pinia";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { Item } from "@/agent/reduce";
import { adoptToken } from "@/api/client";
import type { PaperPayload } from "@/api/generated/api/paper";
import { DELAY } from "@/search/schedule";
import { countLine, marksLine, stepLine, summaryLine } from "@/search/words";
import { useAgentStore } from "@/stores/agent";
import { useCorpusStore } from "@/stores/corpus";
import { usePaperStore } from "@/stores/paper";
import { useSearchStore } from "@/stores/search";

import { HITS, OVERVIEW, SYNC, serving } from "./corpus-data";

function paperOf(citekey: string, texts: readonly string[]): PaperPayload {
  return {
    citekey,
    title: null,
    status: "parsed",
    source: "docling",
    reason: null,
    passages: texts.map((text) => ({ page: 1, label: "text", text, quotable: true })),
  };
}

function show(citekey: string, texts: readonly string[]) {
  const paper = usePaperStore();
  paper.entries[citekey] = { state: "ready", payload: paperOf(citekey, texts), problem: null };
  paper.shown = citekey;
  return paper;
}

const ITEMS = [
  { key: 1, agent: null, kind: "prompt", turn: 1, text: "Which twin?" },
  { key: 2, agent: null, kind: "command", call: "c", tool: "Bash", subject: "grep twin", result: { ok: true, output: "a twin\nthe twin", truncated: false } },
  { key: 3, agent: null, kind: "text", text: "That twin.", open: false },
] as Item[];

async function searched(query = "twin") {
  vi.stubGlobal("fetch", serving({ hits: { [query]: HITS } }));
  const search = useSearchStore();
  search.type(query);
  await vi.advanceTimersByTimeAsync(DELAY);
  return search;
}

beforeEach(() => {
  vi.useFakeTimers();
  setActivePinia(createPinia());
  sessionStorage.setItem("chitragupta.token", "t");
  window.location.hash = "";
  adoptToken(window);
});

afterEach(() => vi.useRealTimers());

describe("the search's words", () => {
  it("counts marks, and papers for the Corpus", () => {
    expect([marksLine(0), marksLine(1), marksLine(14)]).toEqual(["0 matches", "1 match", "14 matches"]);
    expect([countLine("corpus", 12), countLine("paper", 14), countLine("agent", 1)]).toEqual(["12 papers match", "14 matches", "1 match"]);
  });

  it("names the step and the pane it is in", () => {
    expect(stepLine("paper", 2, 14)).toBe("Match 3 of 14 in the paper");
    expect(stepLine("agent", null, 0)).toBe("No match in the conversation");
    expect(stepLine("corpus", 0, 2)).toBe("Match 1 of 2 in the list");
  });

  it("sums up a result over the panes that have one", () => {
    expect(summaryLine({ corpus: 12, paper: 14, agent: 3 })).toBe("12 papers match. 14 matches in the paper. 3 matches in the conversation.");
    expect(summaryLine({ corpus: 1, paper: null, agent: 0 })).toBe("1 paper matches. 0 matches in the conversation.");
    expect(summaryLine({ corpus: null, paper: null, agent: null })).toBe("0 papers match.");
  });
});

describe("the search store's marks", () => {
  it("marks nothing and counts nothing before a result", () => {
    show(OVERVIEW, ["a twin"]);
    const search = useSearchStore();
    expect(search.counts).toEqual({ corpus: null, paper: null, agent: null });
    expect(search.marksAt("paper", 0)).toEqual({ spans: [], current: null });
    expect(search.step(1)).toBeNull();
  });

  it("marks every passage of the shown paper, rendered or not, and counts the marks", async () => {
    const texts = Array.from({ length: 500 }, (_, index) => (index % 100 === 99 ? `twin ${index}` : `passage ${index}`));
    show(OVERVIEW, texts);
    const search = await searched();
    expect(search.counts.paper).toBe(5);
    expect(search.marksAt("paper", 499)).toEqual({ spans: [[0, 4]], current: null });
    expect(search.marksAt("paper", 0).spans).toEqual([]);
  });

  it("marks the conversation's words, and counts the Corpus's hits", async () => {
    useAgentStore().items = ITEMS;
    const search = await searched();
    expect(search.counts).toEqual({ corpus: HITS.length, paper: null, agent: 5 });
    expect(search.marksAt("agent", "2:1").spans).toEqual([[2, 6], [11, 15]]);
  });

  it("follows the paper the reader shows, and stops when it closes", async () => {
    const paper = show(OVERVIEW, ["twin"]);
    paper.entries[SYNC] = { state: "ready", payload: paperOf(SYNC, ["twin twin"]), problem: null };
    const search = await searched();
    expect(search.counts.paper).toBe(1);
    paper.shown = SYNC;
    expect(search.counts.paper).toBe(2);
    paper.close(OVERVIEW);
    expect(paper.shown).toBe(SYNC);
    paper.close(SYNC);
    expect(search.counts.paper).toBeNull();
  });

  it("says a summary of each result, and nothing once cleared", async () => {
    show(OVERVIEW, ["twin", "twin"]);
    useAgentStore().items = ITEMS;
    const search = await searched();
    expect(search.said).toBe("2 papers match. 2 matches in the paper. 5 matches in the conversation.");
    search.clear();
    expect([search.said, search.counts.agent]).toEqual(["", null]);
  });
});

describe("stepping", () => {
  it("goes through the Paper's marks in passage order, then offset, wrapping both ways", async () => {
    show(OVERVIEW, ["twin and twin", "none", "a twin"]);
    const search = await searched();
    expect(search.stepPane).toBe("paper");
    const slots = [1, 1, 1, 1].map(() => search.step(1)?.slot);
    expect(slots).toEqual([0, 0, 2, 0]);
    expect(search.marksAt("paper", 0)).toEqual({ spans: [[0, 4], [9, 13]], current: 0 });
    expect(search.step(-1)).toEqual({ pane: "paper", slot: 2, line: "Match 3 of 3 in the paper" });
    expect(search.marksAt("paper", 2).current).toBe(0);
    expect(search.marksAt("paper", 0).current).toBeNull();
  });

  it("starts from the last match going back", async () => {
    show(OVERVIEW, ["twin", "twin"]);
    const search = await searched();
    expect(search.step(-1)).toEqual({ pane: "paper", slot: 1, line: "Match 2 of 2 in the paper" });
  });

  it("goes through the conversation's marks by item and field", async () => {
    useAgentStore().items = ITEMS;
    const search = await searched();
    search.stepPane = "agent";
    expect([1, 1, 1, 1, 1, 1].map(() => search.step(1)?.slot)).toEqual(["1:0", "2:0", "2:1", "2:1", "3:0", "1:0"]);
  });

  it("moves the Corpus's active row through the hits", async () => {
    const corpus = useCorpusStore();
    const search = await searched();
    search.stepPane = "corpus";
    expect(search.step(1)).toEqual({ pane: "corpus", slot: 1, line: "Match 2 of 2 in the list" });
    expect(corpus.active).toBe(1);
    expect(search.step(1)?.slot).toBe(0);
    expect(search.step(-1)?.slot).toBe(1);
  });

  it("says there is no match in a pane without one", async () => {
    const search = await searched();
    expect(search.step(1)).toEqual({ pane: "paper", slot: null, line: "No match in the paper" });
    search.stepPane = "agent";
    expect(search.step(-1)).toEqual({ pane: "agent", slot: null, line: "No match in the conversation" });
  });

  it("starts again from the first match on a new result, a new paper, or a list grown shorter", async () => {
    const paper = show(OVERVIEW, ["twin", "twin"]);
    paper.entries[SYNC] = { state: "ready", payload: paperOf(SYNC, ["twin"]), problem: null };
    const search = await searched();
    search.step(1);
    search.step(1);
    paper.shown = SYNC;
    expect(search.marksAt("paper", 0).current).toBeNull();
    paper.shown = OVERVIEW;
    search.step(1);
    search.step(1);
    paper.entries[OVERVIEW]!.payload!.passages.pop();
    expect(search.step(1)?.slot).toBe(0);
    search.type("twin twin");
    await vi.advanceTimersByTimeAsync(DELAY);
    expect(search.marksAt("paper", 0).current).toBeNull();
  });
});
