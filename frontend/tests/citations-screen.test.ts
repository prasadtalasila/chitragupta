import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";

import { ANOMALY, answerFor, button, cell, citationsAt, click, DATA, goTo, headers, HOLM, OVERVIEW, POSTERS, prepare, refusal, row, rows, serve, settled, view } from "./citations-fixture";
import { unmountAll } from "./helpers";

beforeEach(prepare);
afterEach(unmountAll);

function header(name: string): HTMLButtonElement {
  return document.querySelector(`[data-citation-table] [data-sort="${name}"]`) as HTMLButtonElement;
}

function ariaSort(name: string): string | null {
  return header(name).closest("th")!.getAttribute("aria-sort");
}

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

  it("says in words that the ledger lacks a corpus paper, and never says it of an outside one", async () => {
    const papers = DATA.whole.papers.map((paper) => (paper.id === ANOMALY ? { ...paper, in_ledger: false } : paper));
    serve(() => Promise.resolve({ ...DATA.whole, papers }));
    await citationsAt();
    expect(papers.filter((paper) => row(paper.id).textContent!.includes("not a parsed paper in your corpus")).map((paper) => paper.id)).toEqual([ANOMALY]);
    const marks = [...cell(ANOMALY, "Paper").querySelectorAll("button ~ span")];
    expect(marks.map((mark) => mark.textContent)).toEqual(["no OpenAlex match", "not a parsed paper in your corpus"]);
    expect(marks[1]!.className).toBe(marks[0]!.className);
    expect(marks[1]!.classList).toContain("text-muted-foreground");
    await click(cell(ANOMALY, "Paper").querySelector("button")!);
    expect(cell(ANOMALY, "Paper").querySelector("button ~ span:last-child")!.classList).not.toContain("text-muted-foreground");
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

  it("gets out of a refused sort by Clear filters, with no filter set", async () => {
    serve((ask) => (ask.sort ? Promise.reject(refusal("usage", "The network has no attribute year.")) : Promise.resolve({ ...DATA.whole })));
    const { citations } = await citationsAt("/corpus/citations/table?sort=year&desc=1");
    expect(view().textContent).toContain("no attribute year");
    await click(button("Clear filters"));
    expect(view().textContent).not.toContain("no attribute year");
    expect(citations.settings).toMatchObject({ sort: null, desc: false });
    expect(rows()).toHaveLength(11);
  });

  it("reads the network again on Try again beside a refusal, and asks the refused question of it", async () => {
    const server = serve((ask) => (ask.filter?.length ? Promise.reject(refusal("usage", "The network has no attribute gone.")) : Promise.resolve({ ...DATA.whole })));
    await citationsAt("/corpus/citations/table?filter=gone:1");
    const before = server.asks().length;
    server.network.mockImplementation((ask) => Promise.resolve({ ...answerFor(ask) }));
    await click(button("Try again"));
    expect(server.asks().slice(before)).toEqual([{}, expect.objectContaining({ filter: ["gone:1"] })]);
    expect(rows()).toEqual(DATA.reviews.papers.map((paper) => paper.id));
  });

  it("reverses a sort on a second click made before the first is answered", async () => {
    const server = serve((ask) => (ask.sort ? new Promise(() => {}) : Promise.resolve({ ...DATA.whole })));
    const { citations } = await citationsAt();
    header("year").click();
    header("year").click();
    await settled();
    expect(citations.settings).toMatchObject({ sort: "year", desc: false });
    expect(server.asks().at(-1)).toMatchObject({ sort: "year", desc: undefined });
  });

  it("writes the cells once per answer, not again on a selection", async () => {
    const server = serve();
    server.paper.mockReturnValue(new Promise(() => {}));
    await citationsAt();
    const format = vi.spyOn(Intl.NumberFormat.prototype as { format: unknown }, "format", "get");
    const locale = vi.spyOn(Number.prototype, "toLocaleString");
    await click(button("Holm 2017"));
    expect(row(HOLM).getAttribute("aria-selected")).toBe("true");
    expect(format).not.toHaveBeenCalled();
    expect(locale).not.toHaveBeenCalled();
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
    expect(button("Try again")).toBeDefined();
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

describe("the note on an older bibliography", () => {
  it("follows the newest answer, filtered or whole", async () => {
    const server = serve((ask) => Promise.resolve({ ...answerFor(ask), stale: !ask.filter?.length, built: "2026-12-03" }));
    const { citations } = await citationsAt();
    const note = () => view().querySelector("[data-stale]")?.textContent ?? null;
    expect(note()).toContain("3 Dec 2026");
    citations.setFilter("work_type", ["review"]);
    await settled();
    expect(note()).toBeNull();
    server.network.mockImplementation((ask) => (ask.filter?.length ? Promise.reject(new Refusal("no answer")) : Promise.resolve({ ...DATA.whole, stale: true, built: "2026-12-04" })));
    citations.checkAgain();
    await settled();
    expect(note()).toContain("4 Dec 2026");
  });
});
