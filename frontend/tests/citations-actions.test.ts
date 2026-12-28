import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { prepareGraph } from "./citations-canvas-fixture";
import { button, citationsAt, click, DATA, HOLM, OVERVIEW, resize, serve, settled } from "./citations-fixture";
import { unmountAll } from "./helpers";
import { stubPage } from "./paper-dom";

vi.mock("cytoscape", async (original) => (await import("./citations-canvas-fixture")).headless(original));

const into = vi.fn();

beforeEach(() => {
  prepareGraph();
  into.mockClear();
  Element.prototype.scrollIntoView = into as never;
});
afterEach(() => {
  unmountAll();
  vi.unstubAllGlobals();
});

const popup = () => document.querySelector<HTMLElement>("[data-detail-popup]")!;
const names = () => [...popup().querySelectorAll("[data-popup-actions] button")].map((found) => found.textContent?.trim());
const links = () => button("Cites and cited by", popup());
const heads = () => [...popup().querySelectorAll("h4")].map((found) => found.textContent!.replace(/\s+/g, " ").trim());
const at = (id: string, view = "table", more = "") => citationsAt(`/corpus/citations/${view}?sel=${encodeURIComponent(id)}${more}`);

describe("a cited paper's buttons", () => {
  it("offer Open paper for a paper in the ledger alone, then Cites and cited by, then the other view", async () => {
    serve();
    await at(OVERVIEW);
    expect(names()).toEqual(["Open paper", "Cites and cited by", "Open in graph"]);
    unmountAll();
    await at(HOLM, "graph");
    expect(names()).toEqual(["Add to graph", "Cites and cited by", "Open in table"]);
    unmountAll();
    const answer = DATA.paper[OVERVIEW]!;
    serve().paper.mockResolvedValue({ ...answer, paper: { ...answer.paper, in_ledger: false } });
    await at(OVERVIEW);
    expect(names()).toEqual(["Cites and cited by", "Open in graph"]);
  });

  it("Cites and cited by opens in the popup and lists both", async () => {
    serve();
    await at(OVERVIEW);
    expect([links().getAttribute("aria-expanded"), popup().querySelector("#citation-links")]).toEqual(["false", null]);
    await click(links());
    expect(links().getAttribute("aria-expanded")).toBe("true");
    expect(popup().querySelector("#citation-links")).toBe(popup().querySelector(`#${links().getAttribute("aria-controls")}`));
    expect(heads()).toEqual(["Cites · 6 (3 in corpus)", "Cited by · 3 (0 in corpus)"]);
    const open = popup().querySelector("#citation-links")!;
    const kind = popup().querySelector("[data-kind]")!;
    expect(open.compareDocumentPosition(kind) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(popup().querySelector("[data-popup-actions]")!.compareDocumentPosition(open) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    await click(links());
    expect([links().getAttribute("aria-expanded"), popup().querySelector("#citation-links")]).toEqual(["false", null]);
  });

  it("says None in this network for a side with no paper, and closes on choosing one", async () => {
    serve();
    const { citations } = await at(HOLM);
    await click(links());
    expect(popup().textContent).toContain("None in this network.");
    await click(popup().querySelector<HTMLElement>("#citation-links li button")!);
    expect([citations.settings.sel === HOLM, citations.section, links().getAttribute("aria-expanded")]).toEqual([false, null, "false"]);
  });

  it("keeps the section over a paper read and back, and over a new width, and closes it on leaving the page", async () => {
    stubPage();
    serve();
    const { router, citations } = await at(OVERVIEW);
    await click(links());
    await click(button("Open paper", popup()));
    await vi.waitFor(() => expect(popup().hasAttribute("data-reading")).toBe(true));
    router.back();
    await vi.waitFor(() => expect(popup().hasAttribute("data-reading")).toBe(false));
    await settled();
    expect(citations.section).toBe("links");
    resize(1000);
    await settled();
    expect(links().getAttribute("aria-expanded")).toBe("true");
    await router.push("/corpus/usage");
    await settled();
    expect(citations.section).toBeNull();
    await router.push(`/corpus/citations/table?sel=${OVERVIEW}`);
    await settled();
    expect(links().getAttribute("aria-expanded")).toBe("false");
  });

  it("stay in view while the list scrolls, but not in a short window", async () => {
    serve();
    await at(OVERVIEW);
    const bar = () => [...popup().querySelector("[data-popup-actions]")!.classList];
    expect(bar()).toContain("sticky");
    resize(390);
    await settled();
    expect(bar()).not.toContain("sticky");
    expect(bar().some((name) => name.startsWith("[@media(min-height:") && name.endsWith(":sticky"))).toBe(true);
  });
});

describe("Open in table and Open in graph", () => {
  it("change the view, keep the filters and show the paper", async () => {
    serve();
    const { router } = await at(OVERVIEW, "table", "&filter=work_type:review&sort=year&desc=1");
    await click(links());
    await click(button("Open in graph", popup()));
    const query = { filter: "work_type:review", sort: "year", desc: "1", sel: OVERVIEW };
    expect([router.currentRoute.value.path, router.currentRoute.value.query]).toEqual(["/corpus/citations/graph", { ...query, filter: ["work_type:review"], around: [OVERVIEW], show: "node" }]);
    expect([document.querySelector("[data-detail-popup]"), document.activeElement?.hasAttribute("data-citation-scroll")]).toEqual([null, true]);
  });

  it("go from the graph to the table with the row in view and the popup closed", async () => {
    serve();
    const { router, citations } = await at(OVERVIEW, "graph", "&filter=work_type:review");
    await click(button("Open in table", popup()));
    expect([router.currentRoute.value.path, router.currentRoute.value.query]).toEqual(["/corpus/citations/table", { filter: "work_type:review", sel: OVERVIEW, show: "row" }]);
    expect([document.querySelector("[data-detail-popup]"), citations.settings.filters, document.activeElement?.closest("[data-citation-row]")?.getAttribute("data-id")]).toEqual([null, ["work_type:review"], OVERVIEW]);
    expect(into).toHaveBeenCalledTimes(1);
  });
});
