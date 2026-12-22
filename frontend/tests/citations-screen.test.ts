import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { Refusal } from "@/api/client";

import { ANOMALY, answerFor, button, cell, citationsAt, click, DATA, details, goTo, headers, HOLM, OVERVIEW, POSTERS, prepare, refusal, REVIEWS, row, rows, serve, settled, view } from "./citations-fixture";
import { unmountAll } from "./helpers";

beforeEach(prepare);
afterEach(unmountAll);

function heading(): string {
  return document.querySelector("[data-screen-heading]")?.textContent ?? "";
}

function header(name: string): HTMLButtonElement {
  return document.querySelector(`[data-citation-table] [data-sort="${name}"]`) as HTMLButtonElement;
}

function ariaSort(name: string): string | null {
  return header(name).closest("th")!.getAttribute("aria-sort");
}

const parts = '[data-citation-table], [data-split], [data-citation-details], canvas, input, [role="tab"]';

describe("a project without the network file", () => {
  it.each(["table", "graph"])("draws the core's message on %s, with the path and the command, after one request", async (name) => {
    const server = serve(() => Promise.resolve(DATA.absent));
    await citationsAt(`/corpus/citations/${name}?filter=${REVIEWS}&sel=${HOLM}`);
    expect(heading()).toBe(`Citations · ${name === "table" ? "Table" : "Graph"}`);
    expect(view().querySelector("h3")?.textContent).toBe("No citation network yet.");
    expect(view().querySelector("code")?.textContent).toBe(DATA.absent.path);
    expect(view().querySelector("pre")?.textContent).toBe(DATA.absent.build);
    expect(view().textContent!.replace("Check again", "").replace(/\s+/g, "")).toBe(DATA.absent.message.replace(/\s+/g, ""));
    expect([...view().querySelectorAll("button")].map((found) => found.textContent?.trim())).toEqual(["Check again"]);
    expect(view().querySelectorAll(parts)).toHaveLength(0);
    expect(server.network).toHaveBeenCalledTimes(1);
    expect(server.paper).not.toHaveBeenCalled();
  });

  it("asks once more on Check again, and shows the network if it has arrived", async () => {
    const server = serve(() => Promise.resolve(DATA.absent));
    await citationsAt();
    await click(button("Check again"));
    expect(server.network).toHaveBeenCalledTimes(2);
    expect(view().querySelector("pre")).not.toBeNull();
    server.network.mockResolvedValue(DATA.whole);
    await click(button("Check again"));
    expect(server.network).toHaveBeenCalledTimes(3);
    expect(view().querySelector("pre")).toBeNull();
    expect(rows()).toHaveLength(11);
  });
});

describe("a network that could not be read", () => {
  it("says it is loading, then only the core's reason with Try again, then that the server is silent", async () => {
    let fail: (error: Error) => void = () => {};
    const server = serve(() => new Promise((_, reject) => (fail = reject)));
    await citationsAt();
    expect(view().textContent).toContain("Loading the citation network");
    fail(refusal("citation_network", "papers/citation-network.gexf is not valid XML."));
    await settled();
    expect(view().textContent!.trim()).toBe("papers/citation-network.gexf is not valid XML.Try again");
    expect(view().querySelectorAll(parts)).toHaveLength(0);
    await click(button("Try again"));
    fail(new Refusal("no answer"));
    await settled();
    expect(view().textContent).toContain("server is not answering");
    server.network.mockResolvedValue(DATA.whole);
    await click(button("Try again"));
    expect(rows()).toHaveLength(11);
  });
});

describe("the citations table", () => {
  it("lists the papers in the core's order, with a column for each field that is not text, in the payload's order", async () => {
    serve();
    await citationsAt();
    expect(rows()).toEqual(DATA.whole.papers.map((paper) => paper.id));
    expect(rows()).toHaveLength(11);
    expect(headers()).toEqual(["Paper", ...DATA.whole.fields.filter((field) => field.kind !== "text").map((field) => field.label)]);
    expect(headers().slice(0, 4)).toEqual(["Paper", "Corpus links", "Corpus cites", "Corpus cited by"]);
    expect(document.querySelector("[data-citation-details]")?.textContent).toContain("Choose a paper");
  });

  it("gains a column when the network gains a field, and draws the field's name as text", async () => {
    const field = { name: "<b>constructor</b>", label: "<b>constructor</b>", kind: "choice" as const, known: 1, min: null, max: null, choices: [] };
    const own = { ...field, name: "constructor", label: "Constructor" };
    const [first, ...rest] = DATA.whole.papers;
    const papers = [{ ...first!, values: { ...first!.values, [field.name]: ["<i>a</i>", "b"] } }, ...rest];
    serve(() => Promise.resolve({ ...DATA.whole, fields: [...DATA.whole.fields, field, own], papers }));
    await citationsAt();
    expect(headers().slice(-2)).toEqual([field.label, "Constructor"]);
    expect(cell(HOLM, field.label).textContent).toBe("<i>a</i>, b");
    expect(cell(HOLM, "Constructor").textContent).toContain("—");
    expect(view().querySelector("b, i")).toBeNull();
  });

  it("writes numbers with separators, years without, truth as yes or no, and an unknown as a dash", async () => {
    const papers = DATA.whole.papers.map((paper) => (paper.id === OVERVIEW ? { ...paper, values: { ...paper.values, fwci: 0.0004 } } : paper));
    serve(() => Promise.resolve({ ...DATA.whole, papers }));
    await citationsAt();
    expect(cell(HOLM, "Cited by count").textContent).toBe("1,840");
    expect(cell(HOLM, "Cited by count").classList).toContain("text-end");
    expect(cell(HOLM, "Year").textContent).toBe("2017");
    expect(cell(HOLM, "Fwci").textContent).toBe("14.2");
    expect(cell(OVERVIEW, "Fwci").textContent).toBe("0.0004");
    expect(cell(HOLM, "Retracted").textContent).toBe("no");
    expect(cell("W1000000003", "Retracted").textContent).toBe("yes");
    expect(cell(HOLM, "Corpus cites").textContent).toBe("0");
    const unknown = cell(ANOMALY, "Cited by count");
    expect(unknown.querySelector("[aria-hidden]")?.textContent).toBe("—");
    expect(unknown.querySelector(".sr-only")?.textContent).toBe("unknown");
  });

  it("marks a paper's kind by shape and colour, and says in words that it is retracted or has no match", async () => {
    serve();
    await citationsAt();
    const mark = (id: string) => [...row(id).querySelector("[data-mark]")!.classList];
    expect(mark(OVERVIEW)).toEqual(expect.arrayContaining(["rounded-full", "bg-topic-seed"]));
    expect(mark(HOLM)).toContain("bg-topic-keyword");
    expect(mark(HOLM)).not.toContain("rounded-full");
    expect(cell("W1000000003", "Paper").textContent).toContain("retracted");
    expect(cell(ANOMALY, "Paper").textContent).toContain("no OpenAlex match");
    expect(cell(HOLM, "Paper").textContent!.trim()).toBe("Holm 2017");
    expect(cell(OVERVIEW, "Paper").textContent!.trim()).toBe(OVERVIEW);
  });

  it("asks the core for a header's sort: highest first for a number, A to Z for the rest, reversed by a second click", async () => {
    const server = serve();
    const { router } = await citationsAt();
    expect(ariaSort("corpus_links")).toBe("descending");
    expect(ariaSort("name")).toBe("none");
    await click(header("year"));
    expect(server.asks().at(-1)).toMatchObject({ sort: "year", desc: "true" });
    expect(rows()).toEqual(DATA.yearDesc.papers.map((paper) => paper.id));
    expect(ariaSort("year")).toBe("descending");
    expect(ariaSort("corpus_links")).toBe("none");
    expect(router.currentRoute.value.query).toEqual({ sort: "year", desc: "1" });
    await click(header("year"));
    expect(server.asks().at(-1)).toMatchObject({ sort: "year", desc: undefined });
    expect(ariaSort("year")).toBe("ascending");
    await click(header("name"));
    expect(server.asks().at(-1)).toMatchObject({ sort: "name", desc: undefined });
    await click(header("work_type"));
    expect(server.asks().at(-1)).toMatchObject({ sort: "work_type", desc: undefined });
    await click(header("work_type"));
    expect(server.asks().at(-1)).toMatchObject({ sort: "work_type", desc: "true" });
  });

  it("says when no paper matches, beside Clear filters", async () => {
    serve();
    const { citations } = await citationsAt(`/corpus/citations/table?filter=${POSTERS}`);
    expect(view().textContent).toContain("No paper matches these filters");
    expect(document.querySelector("[data-citation-table]")).toBeNull();
    await click(button("Clear filters"));
    expect(citations.settings.filters).toEqual([]);
    expect(rows()).toHaveLength(11);
  });

  it("offers Clear filters once when a refusal follows an empty answer", async () => {
    const server = serve();
    const { citations } = await citationsAt(`/corpus/citations/table?filter=${POSTERS}`);
    server.network.mockRejectedValue(refusal("usage", "The network has no attribute gone."));
    citations.setFilter("gone", ["1"]);
    await settled();
    expect([...view().querySelectorAll("button")].filter((found) => found.textContent?.trim() === "Clear filters")).toHaveLength(1);
  });

  it("does not blame the filters for a network with no papers", async () => {
    serve(() => Promise.resolve({ ...DATA.none, total: 0, filters: [] }));
    await citationsAt();
    expect(view().textContent).not.toContain("No paper matches");
  });

  it("keeps the rows while a new answer is on its way, and beside a refusal with Clear filters or Try again", async () => {
    let fail: (error: Error) => void = () => {};
    const server = serve((ask) => (ask.sort || ask.filter?.length ? new Promise((_, reject) => (fail = reject)) : Promise.resolve(DATA.whole)));
    const { citations } = await citationsAt();
    citations.setFilter("gone", ["1"]);
    await settled();
    expect(rows()).toHaveLength(11);
    fail(refusal("usage", "The network has no attribute gone."));
    await settled();
    expect(rows()).toHaveLength(11);
    expect(view().textContent).toContain("The network has no attribute gone.");
    expect(button("Try again")).toBeUndefined();
    await click(button("Clear filters"));
    expect(view().textContent).not.toContain("no attribute gone");
    citations.setFilter("year", ["2020"]);
    await settled();
    fail(new Refusal("no answer"));
    await settled();
    expect(view().textContent).toContain("server is not answering");
    server.network.mockImplementation((ask) => Promise.resolve(answerFor(ask)));
    await click(button("Try again"));
    expect(rows()).toEqual(DATA.reviews.papers.map((paper) => paper.id));
  });

  it("notes a network built from an older bibliography, with its date and the command", async () => {
    const server = serve(() => Promise.resolve({ ...DATA.whole, stale: true, built: "2026-12-03" }));
    await citationsAt();
    const note = () => view().querySelector("[data-stale]")!.textContent!.replace(/\s+/g, " ").trim();
    expect(note()).toBe(`Built 3 Dec 2026 from an older bibliography. Papers added since are not here. To rebuild: ${DATA.whole.build}`);
    server.network.mockResolvedValue({ ...DATA.whole, stale: true, built: "2026-99-01" });
    await goTo("ledger");
    await goTo("citations-table");
    expect(note()).toMatch(/^Built 2026-99-01 from an older bibliography\./);
    server.network.mockResolvedValue({ ...DATA.whole, stale: true, built: null });
    await goTo("ledger");
    await goTo("citations-table");
    expect(note()).toMatch(/^Built from an older bibliography\./);
    server.network.mockResolvedValue(DATA.whole);
    await goTo("ledger");
    await goTo("citations-table");
    expect(view().querySelector("[data-stale]")).toBeNull();
  });
});

describe("the graph until it has a canvas", () => {
  it("shows the same split with no table and nothing in its place", async () => {
    serve();
    await citationsAt(`/corpus/citations/graph?sel=${HOLM}`);
    expect(document.querySelector("[data-citation-table]")).toBeNull();
    expect(document.querySelector("[data-split-first]")?.textContent?.trim()).toBe("");
    expect(details().querySelector("h3")?.textContent).toContain("Shadow Models");
  });
});

describe("the citation settings", () => {
  const every = `filter=${REVIEWS}&filter=year:2020..&find=twin&sort=year&desc=1&sel=${HOLM}`;
  const wanted = { filters: [REVIEWS, "year:2020.."], find: "twin", sort: "year", desc: true, sel: HOLM };

  it.each(["table", "graph"])("open from a shared link at %s and write the same link back", async (name) => {
    serve();
    const { citations, router } = await citationsAt(`/corpus/citations/${name}?${every}`);
    expect(citations.settings).toEqual(wanted);
    expect(new URLSearchParams(router.currentRoute.value.fullPath.split("?")[1]).toString()).toBe(new URLSearchParams(every).toString());
  });

  it("survive Table to Graph without another read of the network, follow Back, and are dropped on leaving Citations", async () => {
    const server = serve();
    const { citations, router } = await citationsAt(`/corpus/citations/table?${every}`);
    const asked = server.asks().length;
    await goTo("citations-graph");
    expect(router.currentRoute.value.path).toBe("/corpus/citations/graph");
    expect(citations.settings).toEqual(wanted);
    expect(server.asks()).toHaveLength(asked);
    await router.push(`/corpus/citations/graph?sel=${ANOMALY}`);
    await settled();
    expect(citations.settings).toEqual({ filters: [], find: "", sort: null, desc: false, sel: ANOMALY });
    await goTo("ledger");
    expect(router.currentRoute.value.fullPath).toBe("/corpus/ledger");
    await goTo("citations-table");
    expect(router.currentRoute.value.fullPath).toBe("/corpus/citations/table");
    expect(citations.settings.sel).toBeNull();
    expect(server.asks().at(-1)).toEqual({});
  });

  it("are not taken from another screen's URL on the way out", async () => {
    const server = serve();
    const { router } = await citationsAt();
    await router.push("/corpus/search?sort=title&desc=1&sel=x");
    await settled();
    expect(server.asks()).toEqual([{}]);
    expect(server.paper).not.toHaveBeenCalled();
  });
});
