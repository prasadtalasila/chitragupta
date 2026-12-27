import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { Refusal } from "@/api/client";

import { button, citationsAt, click, DATA, details, HOLM, prepare, refusal, row, serve, settled } from "./citations-fixture";
import { unmountAll } from "./helpers";

beforeEach(prepare);
afterEach(unmountAll);

const body = () => document.querySelector("[data-popup-body]") as HTMLElement;
const popup = () => document.querySelector("[data-detail-popup]");

async function chosen() {
  const server = serve();
  return { server, ...(await citationsAt(`/corpus/citations/table?sel=${HOLM}`)) };
}

describe("the details popup of the Citations views", () => {
  it("starts at the top with the focus for a neighbour of the same name", async () => {
    const holm = DATA.paper[HOLM]!;
    const twin = { ...holm.paper, id: "W1000000077" };
    const server = serve(() => Promise.resolve({ ...DATA.whole, papers: [...DATA.whole.papers, twin] }));
    server.paper.mockResolvedValue({ ...holm, cites: [twin] });
    const { citations } = await citationsAt(`/corpus/citations/table?sel=${HOLM}`);
    await click(button("Cites and cited by", details()));
    body().scrollTop = 40;
    const again = button("Holm 2017", details());
    again.focus();
    server.paper.mockReturnValue(new Promise(() => {}));
    await click(again);
    expect(citations.settings.sel).toBe("W1000000077");
    expect([body().scrollTop, document.activeElement]).toEqual([0, body()]);
  });

  it("keeps the focus in the popup when Try again goes", async () => {
    const { server } = await chosen();
    server.paper.mockRejectedValue(refusal("locked", "The ledger is busy."));
    await click(button("Krogh 2026"));
    server.paper.mockReturnValue(new Promise(() => {}));
    button("Try again", details()).focus();
    await click(button("Try again", details()));
    expect(document.activeElement).toBe(body());
  });

  it("closes when the network read again no longer holds the paper, also after a failed read, and stays for a filter that hides it", async () => {
    const { server, citations } = await chosen();
    citations.setFilter("work_type", ["poster"]);
    await settled();
    expect(row(HOLM)).toBeNull();
    expect(popup()?.getAttribute("aria-label")).toBe("Holm 2017");
    citations.clearFilters();
    await settled();
    server.network.mockRejectedValue(new Refusal("no answer"));
    citations.checkAgain();
    await settled();
    server.network.mockResolvedValue({ ...DATA.whole, papers: DATA.whole.papers.filter((paper) => paper.id !== HOLM), edges: [] });
    citations.checkAgain();
    await settled();
    expect([citations.settings.sel, popup()]).toEqual([null, null]);
    citations.select("W1000000099");
    citations.checkAgain();
    await settled();
    expect(details().textContent).toContain("no longer in the network");
  });

  it.each([true, false])("says why a link after leaving the page cannot be shown, the paper still chosen when it was left: %s", async (still) => {
    const { server, citations, router } = await chosen();
    if (!still) citations.select(null);
    await settled();
    await router.push("/corpus/usage");
    await settled();
    server.network.mockResolvedValue({ ...DATA.whole, papers: DATA.whole.papers.filter((paper) => paper.id !== HOLM), edges: [] });
    server.paper.mockRejectedValue(refusal("not_found", "not there"));
    await router.push(`/corpus/citations/table?sel=${HOLM}`);
    await settled();
    expect(citations.settings.sel).toBe(HOLM);
    expect(details().textContent).toContain("no longer in the network");
  });

  it("comes back with the file when it was missing for a moment", async () => {
    const { server, citations } = await chosen();
    server.network.mockResolvedValue(DATA.absent);
    citations.checkAgain();
    await settled();
    expect(popup()).toBeNull();
    server.network.mockResolvedValue(DATA.whole);
    citations.checkAgain();
    await settled();
    expect(popup()?.getAttribute("aria-label")).toBe("Holm 2017");
  });

  it("draws the table over the whole pane, opens on a click, closes on ✕ and lets the choice go", async () => {
    serve();
    const { citations } = await citationsAt("/corpus/citations/table", 390);
    expect(document.querySelector("[data-split]")).toBeNull();
    button("Holm 2017").focus();
    await click(button("Holm 2017"));
    expect(document.querySelector('[role="dialog"]')?.getAttribute("aria-label")).toBe("Holm 2017");
    await click(document.querySelector('[data-detail-popup] [aria-label="Close"]') as HTMLElement);
    expect([citations.settings.sel, document.querySelector('[role="dialog"]')]).toEqual([null, null]);
    expect(document.activeElement).toBe(button("Holm 2017"));
  });
});
