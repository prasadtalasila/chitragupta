import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { ABSENT, collections, FACTORY, OVERVIEW, ROWS, summary } from "./corpus-data";
import { dossierEntry, unmountAll } from "./helpers";
import { LIST } from "./landing-data";
import { button, choose, settle, stubLanding, text } from "./landing-dom";
import { advanced, create, dialog, field, INIT, labelled, ledgerAt, reasons, say, sentTo, tick, type, watching } from "./new-draft-dom";

beforeEach(() => {
  watching(stubLanding());
});

afterEach(unmountAll);

const PICKER = "[data-style-picker]";

async function opened(plan: Parameters<typeof dialog>[0] = {}) {
  const made = await dialog(plan);
  await say("Title", "Twin");
  await advanced("4 Outline");
  await tick("Learn the style");
  await settle();
  return made;
}

function boxes(kind: string): HTMLInputElement[] {
  return [...document.querySelectorAll<HTMLInputElement>(`${PICKER} input[type=${kind}]`)];
}

function alerted(): string | undefined {
  return document.querySelector(`${PICKER} [role=alert]`)?.textContent ?? undefined;
}

const MISSING = (path: string) => (path.includes("?") ? ABSENT : summary());
const UNREADABLE = (path: string) => (path.includes("?") ? { not: "a ledger" } : summary());

describe("the style picker", () => {
  it("sends the chosen collection and warns when some of its papers are not parsed", async () => {
    const { fetcher } = await opened();
    expect((fetcher.mock.calls as unknown as [string][]).filter(([path]) => path.includes("collection")).map(([path]) => path)).toHaveLength(1);
    expect(text()).toContain("Digital Twins3 papers · 3 parsed");
    expect(text()).toContain("Digital Twins / Operations2 papers · 1 parsed");
    expect(button("Create draft").disabled).toBe(true);
    expect(reasons()).toEqual(["Learning the style needs a collection: pick one"]);
    field("Digital Twins /").click();
    await settle();
    expect(document.querySelector("[data-unparsed]")?.textContent?.trim()).toBe("1 papers in this collection are not parsed yet. Sync first, or pick papers instead.");
    field("Digital Twins3").click();
    await settle();
    expect(document.querySelector("[data-unparsed]")).toBeNull();
    await create();
    expect(sentTo(fetcher, INIT)[0]!.style_from).toBe('collection "twins"');
  });

  it("picks papers from the search and offers no box that becomes a key", async () => {
    const { fetcher } = await opened();
    await choose("Papers");
    expect([...document.querySelectorAll<HTMLInputElement>(`${PICKER} input`)].map((box) => box.type)).toEqual(["search"]);
    expect(text()).toContain("There is no box to type one in.");
    expect(reasons()).toEqual(["Learning the style needs papers: pick at least one"]);
    type(labelled("Search all papers"), "anomaly");
    await settle();
    const rows = boxes("checkbox");
    expect(rows.map((row) => row.disabled)).toEqual(ROWS.map((row) => row.status !== "parsed"));
    expect(text()).toContain("not parsed, can't be picked");
    expect(text()).toContain(`${FACTORY} · No title, 2022`);
    rows[0]!.click();
    rows[2]!.click();
    await settle();
    expect(text()).toContain(`Picked: ${OVERVIEW}, ${FACTORY}`);
    rows[2]!.click();
    await settle();
    expect(text()).toContain(`Picked: ${OVERVIEW}`);
    await create();
    expect(sentTo(fetcher, INIT)[0]!.style_from).toBe(OVERVIEW);
  });

  it("clears the list on an empty search and keeps the newest answer", async () => {
    await opened();
    await choose("Papers");
    type(labelled("Search all papers"), "anomaly");
    type(labelled("Search all papers"), "other");
    await settle();
    expect(boxes("checkbox")).toHaveLength(1);
    type(labelled("Search all papers"), " ");
    await settle();
    expect(boxes("checkbox")).toHaveLength(0);
  });

  it("lists only drafts with a learnt style and sends the chosen one", async () => {
    const styled = { ...LIST, dossiers: [dossierEntry("twin", { draft: "content/drafts/twin.md" }), dossierEntry("sty", { draft: "content/drafts/sty.md", style: "citekeys (2 papers)" }), dossierEntry("gone", { draft: null, draft_missing: true, style: "citekeys (1 papers)" })] };
    const { fetcher } = await opened({ list: styled });
    await choose("Same as a draft");
    expect(boxes("radio")).toHaveLength(1);
    expect(text()).toContain("content/drafts/sty.mdcitekeys (2 papers)");
    expect(reasons()).toEqual(["Learning the style needs a draft: pick one"]);
    field("content/drafts/sty.md").click();
    await settle();
    await create();
    const body = sentTo(fetcher, INIT)[0]!;
    expect([body.style_like, body.style_from]).toEqual(["content/drafts/sty.md", undefined]);
  });

  it("says so when no draft has a learnt style", async () => {
    await opened();
    await choose("Same as a draft");
    expect(text()).toContain("No draft has a learnt style yet.");
  });

  it("says so when the ledger holds no collections", async () => {
    await opened({ ledgerAt: (path) => (path.includes("?") ? collections([]) : summary()) });
    expect(text()).toContain("No collections recorded.");
  });

  it("treats a missing ledger as nothing to pick", async () => {
    await opened({ ledgerAt: MISSING });
    expect(text()).toContain("No collections recorded.");
    await choose("Papers");
    type(labelled("Search all papers"), "x");
    await settle();
    expect(boxes("checkbox")).toHaveLength(0);
  });

  it("shows a ledger that cannot be read, and a search that fails", async () => {
    await opened({ ledgerAt: UNREADABLE });
    expect(alerted()).toContain("cannot read");
    await choose("Papers");
    type(labelled("Search all papers"), "x");
    await settle();
    expect(alerted()).toContain("cannot read");
  });

  it("keeps working from the shared ledger fixture", () => {
    expect(ledgerAt("/api/corpus/ledger")).toEqual(summary());
  });
});
