import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import type { CitationsPaper } from "@/api/generated/corpus/citations";

import { ANOMALY, button, citationsAt, click, DATA, details, HOLM, OVERVIEW, prepare, refusal, row, serve, settled, withPaper } from "./citations-fixture";
import { unmountAll } from "./helpers";
import { INTEROP, stubPage } from "./paper-dom";

beforeEach(prepare);
afterEach(() => {
  unmountAll();
  vi.unstubAllGlobals();
});

async function detailsOf(id: string, answer?: CitationsPaper) {
  const server = serve();
  if (answer) server.paper.mockResolvedValue(answer);
  return { server, ...(await citationsAt(`/corpus/citations/table?sel=${encodeURIComponent(id)}`)) };
}

function value(label: string): HTMLElement {
  const term = [...details().querySelectorAll("dt")].find((found) => found.textContent === label);
  return term?.nextElementSibling as HTMLElement;
}

function links(root: ParentNode = details()): [string, string][] {
  return [...root.querySelectorAll("a")].map((link) => [link.textContent!.trim(), link.getAttribute("href")!]);
}

const ids = () => [...details().querySelectorAll("[data-ids] > *")].map((found) => found.textContent!.replace(/\s+/g, " ").trim());
const popup = () => document.querySelector<HTMLElement>("[data-detail-popup]")!;
const reader = () => popup().querySelector("[data-reader-heading]");

async function opened() {
  const mounted = await detailsOf(OVERVIEW);
  stubPage();
  const open = button("Open paper", details());
  open.focus();
  await click(open);
  await vi.waitFor(() => expect(popup().querySelectorAll("article[data-passage]")).toHaveLength(3));
  return { ...mounted, open };
}

function text(selector: string): string {
  return details().querySelector(selector)!.textContent!.replace(/\s+/g, " ").trim();
}

describe("a citation paper's details", () => {
  it("open from the table, marking the row", async () => {
    serve();
    await citationsAt();
    await click(button("Holm 2017"));
    expect(row(HOLM).getAttribute("aria-selected")).toBe("true");
    expect(text("h3")).toBe("Shadow Models for Machines (made-up paper)");
    expect(text("[data-byline]")).toBe("Petra Holm, Quinn Quist · Made-up Journal");
    expect(text("[data-kind]")).toBe("Outside");
    expect(ids()).toEqual([`OpenAlex ${HOLM}`, "DOI 10.5555/made-up.1"]);
    expect(links(details().querySelector("[data-ids]")!)).toEqual([
      [HOLM, `https://openalex.org/${HOLM}`],
      ["10.5555/made-up.1", "https://doi.org/10.5555/made-up.1"],
    ]);
  });

  it("have a row for each field the paper has a value for, in the payload's order, by label", async () => {
    await detailsOf(HOLM);
    const { fields, paper } = DATA.paper[HOLM]!;
    const expected = fields.filter((field) => field.name in paper.values && !["title", "authors", "venue", "doi", "openalex"].includes(field.name)).map((field) => field.label);
    expect([...details().querySelectorAll("dt")].map((found) => found.textContent)).toEqual(expected);
    expect(value("Cited by count").textContent).toBe("1,840");
    expect(value("Year").textContent).toBe("2017");
    expect(value("Retracted").textContent).toBe("no");
  });

  it("link a DOI and every http or https value safely, and nothing else", async () => {
    const values = { doi: "10.1/a b#c", site: ["http://example.org/x", "plain"], bad: "javascript:alert(1)", markup: "<img src=x>", broken: "https://", mail: "mailto:a@example.org" };
    await detailsOf(HOLM, withPaper(values, ["site", "bad", "markup", "broken", "mail"].map((name) => ({ name }))));
    expect(links(details().querySelector("[data-ids]")!)[1]).toEqual(["10.1/a b#c", "https://doi.org/10.1/a%20b%23c"]);
    expect(links(details().querySelector("dl")!)).toEqual([
      [`https://example.org/${HOLM}.pdf`, `https://example.org/${HOLM}.pdf`],
      ["http://example.org/x", "http://example.org/x"],
    ]);
    expect(value("SITE").textContent).toBe("http://example.org/x, plain");
    expect(value("BAD").textContent).toBe("javascript:alert(1)");
    expect(value("MARKUP").textContent).toBe("<img src=x>");
    expect(details().querySelector("img")).toBeNull();
    const outside = [...details().querySelectorAll("a")];
    expect(outside.every((link) => link.getAttribute("rel") === "noopener noreferrer" && link.target === "_blank")).toBe(true);
  });

  it("link a DOI already written as a URL as it is", async () => {
    await detailsOf(HOLM, withPaper({ doi: "https://doi.org/10.1/a" }));
    expect(links(value("Doi"))).toEqual([["https://doi.org/10.1/a", "https://doi.org/10.1/a"]]);
  });

  it("link a corpus paper to OpenAlex and its DOI, without repeating them in the rows", async () => {
    const answer = DATA.paper[OVERVIEW]!;
    await detailsOf(OVERVIEW, { ...answer, paper: { ...answer.paper, values: { ...answer.paper.values, doi: "10.5555/made-up.7" } } });
    expect(ids()).toEqual(["OpenAlex W2000000001", "DOI 10.5555/made-up.7"]);
    expect(links(details().querySelector("[data-ids]")!)).toEqual([
      ["W2000000001", "https://openalex.org/W2000000001"],
      ["10.5555/made-up.7", "https://doi.org/10.5555/made-up.7"],
    ]);
    expect([value("Openalex"), value("Doi")]).toEqual([undefined, undefined]);
  });

  it("draw each link only when it is known, and no line without any", async () => {
    await detailsOf(OVERVIEW);
    expect(ids()).toEqual(["OpenAlex W2000000001"]);
    unmountAll();
    await detailsOf(ANOMALY);
    expect(details().querySelector("[data-ids]")).toBeNull();
  });

  it("keep an odd ID or DOI as text in its row, and link each good one of a list", async () => {
    const answer = DATA.paper[OVERVIEW]!;
    const values = { ...answer.paper.values, openalex: "A12", doi: ["10.1/a", "see page 3", "10.1.2/b"] };
    await detailsOf(OVERVIEW, { ...answer, paper: { ...answer.paper, values } });
    expect(ids()).toEqual(["DOI 10.1/a, 10.1.2/b"]);
    expect(value("Openalex").textContent).toBe("A12");
    expect(value("Doi").textContent).toBe("see page 3");
    expect(links(details().querySelector("dl")!)).toEqual([]);
  });

  it("keep an outside paper's own openalex value when it is not its ID", async () => {
    await detailsOf(HOLM, withPaper({ openalex: ["W7", HOLM] }));
    expect(ids()[0]).toBe(`OpenAlex ${HOLM}`);
    expect(value("Openalex").textContent).toBe("W7");
  });

  it("link a corpus paper to the reader only when the ledger has it", async () => {
    await detailsOf(OVERVIEW);
    expect(text("[data-kind]")).toBe(`In corpus · ${OVERVIEW}`);
    expect(links(details().querySelector("[data-kind]")!)).toEqual([[OVERVIEW, `#/paper/${OVERVIEW}`]]);
    await click(details().querySelector<HTMLElement>("[data-kind] a")!);
    expect(window.location.hash).toContain("/corpus/citations/");
    expect(document.querySelector("[data-detail-popup]")!.getAttribute("data-reading")).toBe(OVERVIEW);
    unmountAll();
    const answer = DATA.paper[OVERVIEW]!;
    await detailsOf(OVERVIEW, { ...answer, paper: { ...answer.paper, in_ledger: false, title: null, authors: [], venue: null } });
    expect(text("h3")).toBe(OVERVIEW);
    expect(details().querySelector("[data-byline]")).toBeNull();
    expect(links(details().querySelector("[data-kind]")!)).toEqual([]);
    expect(text("[data-kind]")).toBe(`In corpus · ${OVERVIEW}`);
  });

  it("do not link an outside paper whose ID is not OpenAlex's", async () => {
    await detailsOf("W1/../x", withPaper({}, [], { id: "W1/../x", authors: [] }));
    expect(text("[data-kind]")).toBe("Outside · W1/../x");
    expect(ids()).toEqual(["DOI 10.5555/made-up.1"]);
    expect(text("[data-byline]")).toBe("Made-up Journal");
  });

  it("draw the core's advice as it is, one note per entry, and have none of their own", async () => {
    await detailsOf(ANOMALY);
    const notes = () => [...details().querySelectorAll("[data-advice]")].map((found) => found.textContent);
    expect(notes()).toEqual(DATA.paper[ANOMALY]!.advice);
    unmountAll();
    await detailsOf(ANOMALY, { ...DATA.paper[ANOMALY]!, advice: ["One <b>note</b>.", "Two."] });
    expect(notes()).toEqual(["One <b>note</b>.", "Two."]);
    unmountAll();
    await detailsOf(OVERVIEW);
    expect(notes()).toEqual([]);
    expect(details().textContent).not.toMatch(/reference manager|cannot cite/);
  });

  it("list what the paper cites and is cited by, counting the corpus, and select a neighbour", async () => {
    const { citations } = await detailsOf(OVERVIEW);
    await click(button("Cites and cited by", details()));
    const heads = () => [...details().querySelectorAll("h4")].map((found) => found.textContent!.replace(/\s+/g, " ").trim());
    expect(heads()).toEqual(["Cites · 6 (3 in corpus)", "Cited by · 3 (0 in corpus)"]);
    await click(button("Holm 2017", details()));
    expect([citations.settings.sel, heads()]).toEqual([HOLM, []]);
    await click(button("Cites and cited by", details()));
    expect(heads()).toEqual(["Cites · 0", "Cited by · 4 (4 in corpus)"]);
    expect(details().textContent).toContain("None in this network.");
  });

  it("say when the network no longer holds the paper, what else went wrong, and that one is being read", async () => {
    const { server } = await detailsOf("W1000000099");
    expect(details().textContent).toBe("This paper is no longer in the network.");
    server.paper.mockReturnValue(new Promise(() => {}));
    await click(button("Holm 2017"));
    expect(details().textContent).toBe("Reading Holm 2017…");
    server.paper.mockRejectedValue(new Refusal("no answer"));
    await click(button("Iversen 2019"));
    expect(details().textContent).toContain("The server is not answering.");
    server.paper.mockRejectedValue(refusal("locked", "The ledger is busy."));
    await click(button("Try again", details()));
    expect(details().textContent).toContain("The ledger is busy.");
    server.paper.mockResolvedValue({ ...DATA.paper[HOLM]!, paper: { ...DATA.paper[HOLM]!.paper, id: "W1000000002" } });
    await click(button("Try again", details()));
    expect(text("h3")).toContain("Shadow Models");
  });

  it("put the next paper's name in place of the old card, and keep the card while the same paper is read again", async () => {
    const { server, citations } = await detailsOf(HOLM);
    expect(details().getAttribute("aria-busy")).toBe("false");
    server.paper.mockReturnValue(new Promise(() => {}));
    citations.paper.retry();
    await settled();
    expect(details().getAttribute("aria-busy")).toBe("true");
    expect(details().querySelector("h3")).not.toBeNull();
    await click(button("Krogh 2026"));
    expect(details().getAttribute("aria-busy")).toBe("true");
    expect(details().textContent).toBe("Reading Krogh 2026…");
    citations.setFilter("work_type", ["review"]);
    citations.select("W1000000002");
    await settled();
    expect(details().textContent).toBe("Reading Iversen 2019…");
    citations.select("W1000000098");
    await settled();
    expect(details().textContent).toBe("Reading W1000000098…");
  });

  it("offer Open paper for a corpus paper in the ledger alone", async () => {
    await detailsOf(OVERVIEW);
    expect(button("Open paper", details())).toBeDefined();
    unmountAll();
    await detailsOf(HOLM);
    expect(button("Open paper", details())).toBeUndefined();
    unmountAll();
    const answer = DATA.paper[OVERVIEW]!;
    await detailsOf(OVERVIEW, { ...answer, paper: { ...answer.paper, in_ledger: false } });
    expect(button("Open paper", details())).toBeUndefined();
  });

  it("open the whole paper in the popup, and give the focus back on Esc with the paper still chosen", async () => {
    const { citations, open, router } = await opened();
    expect(router.currentRoute.value.query).toEqual({ sel: OVERVIEW, read: OVERVIEW });
    expect(popup().getAttribute("aria-label")).toBe(OVERVIEW);
    expect(popup().classList).toContain("inset-0");
    expect(document.activeElement).toBe(reader());
    expect(reader()!.textContent).toBe("Digital Twins: Definitions, Distinctions, and a Short Taxonomy");
    expect(popup().querySelector("[data-matched]")).toBeNull();
    expect(document.querySelector("[data-source-overlay]")).toBeNull();
    document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await vi.waitFor(() => expect(reader()).toBeNull());
    await settled();
    expect(document.activeElement).toBe(open);
    expect(citations.settings.sel).toBe(OVERVIEW);
    expect(router.currentRoute.value.query).toEqual({ sel: OVERVIEW });
  });

  it("keep the paper over a filter and close with it on ✕", async () => {
    const { citations, router } = await opened();
    citations.setFilter("work_type", ["review"]);
    await settled();
    expect(router.currentRoute.value.query).toEqual({ filter: ["work_type:review"], sel: OVERVIEW, read: OVERVIEW });
    await click(popup().querySelector('[aria-label="Close"]') as HTMLElement);
    expect(popup()).toBeNull();
    expect(router.currentRoute.value.query).toEqual({ filter: ["work_type:review"] });
  });

  it("drop the paper read when another is chosen, and do not open that one", async () => {
    const { server, citations } = await opened();
    const answer = DATA.paper[OVERVIEW]!;
    server.paper.mockResolvedValue({ ...answer, paper: { ...answer.paper, id: "sample_dt_sync_2023", title: "Another" } });
    citations.select("sample_dt_sync_2023");
    await settled();
    expect(text("h3")).toBe("Another");
    expect(button("Open paper", details())).toBeDefined();
    expect(reader()).toBeNull();
  });

  it("are not drawn for a link that names a paper to read and no choice, which Esc closes", async () => {
    stubPage();
    prepare();
    serve();
    const { router } = await citationsAt(`/corpus/citations/graph?read=${INTEROP}`);
    await vi.waitFor(() => expect(popup()?.textContent).toContain(`No passages to show for ${INTEROP}.`));
    expect(popup().textContent).toContain("no current parsed text");
    expect([details(), button("‹ Details")]).toEqual([null, undefined]);
    document.activeElement!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settled();
    expect([popup(), router.currentRoute.value.query]).toEqual([null, {}]);
  });
});
