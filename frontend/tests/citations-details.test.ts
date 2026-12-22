import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { Refusal } from "@/api/client";
import type { CitationsPaper } from "@/api/generated/corpus/citations";

import { ANOMALY, button, citationsAt, click, DATA, details, HOLM, OVERVIEW, prepare, refusal, row, serve, settled, withPaper } from "./citations-fixture";
import { unmountAll } from "./helpers";

beforeEach(prepare);
afterEach(unmountAll);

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
    expect(text("[data-kind]")).toBe(`Outside · OpenAlex ${HOLM}`);
    expect(links(details().querySelector("[data-kind]")!)).toEqual([[HOLM, `https://openalex.org/${HOLM}`]]);
  });

  it("have a row for each field the paper has a value for, in the payload's order, by label", async () => {
    await detailsOf(HOLM);
    const { fields, paper } = DATA.paper[HOLM]!;
    const expected = fields.filter((field) => field.name in paper.values && !["title", "authors", "venue"].includes(field.name)).map((field) => field.label);
    expect([...details().querySelectorAll("dt")].map((found) => found.textContent)).toEqual(expected);
    expect(value("Cited by count").textContent).toBe("1,840");
    expect(value("Year").textContent).toBe("2017");
    expect(value("Retracted").textContent).toBe("no");
  });

  it("link a DOI and every http or https value safely, and nothing else", async () => {
    const values = { doi: "10.1/a b#c", site: ["http://example.org/x", "plain"], bad: "javascript:alert(1)", markup: "<img src=x>", broken: "https://", mail: "mailto:a@example.org" };
    await detailsOf(HOLM, withPaper(values, ["site", "bad", "markup", "broken", "mail"].map((name) => ({ name }))));
    expect(links(details().querySelector("dl")!)).toEqual([
      ["10.1/a b#c", "https://doi.org/10.1/a%20b%23c"],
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

  it("link a corpus paper to the reader only when the ledger has it", async () => {
    await detailsOf(OVERVIEW);
    expect(text("[data-kind]")).toBe(`In corpus · ${OVERVIEW}`);
    expect(links(details().querySelector("[data-kind]")!)).toEqual([[OVERVIEW, `#/paper/${OVERVIEW}`]]);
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
    expect(links(details().querySelector("[data-kind]")!)).toEqual([]);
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
    const heads = () => [...details().querySelectorAll("h4")].map((found) => found.textContent!.replace(/\s+/g, " ").trim());
    expect(heads()).toEqual(["Cites · 6 (3 in corpus)", "Cited by · 3 (0 in corpus)"]);
    await click(button("Holm 2017", details()));
    expect(citations.settings.sel).toBe(HOLM);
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

  it("come forward when a paper is chosen where the table and the details are tabs", async () => {
    serve();
    await citationsAt("/corpus/citations/table", 390);
    const tabs = () => [...document.querySelectorAll('[data-citations-view] [role="tab"]')].map((tab) => [tab.textContent, tab.getAttribute("data-state")]);
    expect(tabs()).toEqual([["Table", "active"], ["Details", "inactive"]]);
    await click(button("Holm 2017"));
    await settled();
    expect(tabs()).toEqual([["Table", "inactive"], ["Details", "active"]]);
  });
});
