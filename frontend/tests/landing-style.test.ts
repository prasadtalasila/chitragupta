import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { ABSENT, FACTORY, OVERVIEW, summary } from "./corpus-data";
import { dossierEntry, unmountAll } from "./helpers";
import { LIST } from "./landing-data";
import { button, choose, settle, stubLanding, text } from "./landing-dom";
import { advanced, create, dialog, field, INIT, ledgerAt, reasons, say, sentTo, tick, watching } from "./new-draft-dom";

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

const pick = (id: string) => document.querySelector<HTMLButtonElement>(`${PICKER} [data-pick="${id}"]`)!;

async function press(id: string): Promise<void> {
  pick(id).click();
  await settle();
  await settle();
}

function alerted(): string | undefined {
  return document.querySelector(`${PICKER} [role=alert]`)?.textContent ?? undefined;
}

const MISSING = (path: string) => (path.includes("?") ? ABSENT : summary());
const UNREADABLE = (path: string) => (path.includes("?") ? { not: "a ledger" } : summary());

describe("the style picker", () => {
  it("offers one picker for collections and papers, and keeps a draft's style as its own choice", async () => {
    await opened();
    expect([...document.querySelectorAll(`${PICKER} [role=tab]`)].map((tab) => tab.textContent)).toEqual(["Collections and papers", "Same as a draft"]);
    expect([boxes("checkbox"), boxes("radio")]).toEqual([[], []]);
    expect(pick("collection:twins").textContent).toContain("3 papers");
    expect(pick("collection:twins.operations").disabled).toBe(true);
    expect(reasons()).toEqual(["Learning the style needs papers: choose a collection or a paper"]);
    expect(button("Create draft").disabled).toBe(true);
  });

  it("sends the choices as a list, by the names of the collections", async () => {
    const { fetcher } = await opened();
    await press("collection:twins");
    await press(`paper:${FACTORY}`);
    expect(document.querySelector(`${PICKER} [data-count]`)!.textContent).toContain("3 different papers");
    expect(reasons()).toEqual([]);
    await create();
    expect(sentTo(fetcher, INIT)[0]!.style_from).toEqual(['collection "Digital Twins"', FACTORY]);
  });

  it("keeps the choices when another step is shown meanwhile", async () => {
    await opened();
    await press(`paper:${OVERVIEW}`);
    await choose("3 Argument");
    await choose("4 Outline");
    await settle();
    expect(document.querySelectorAll(`${PICKER} [data-chip]`)).toHaveLength(1);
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

  it("offers nothing where there is no ledger yet, and shows one that cannot be read", async () => {
    await opened({ ledgerAt: MISSING });
    expect([document.querySelectorAll(`${PICKER} [data-pick]`).length, document.querySelector(`${PICKER} [data-picker-none]`)!.textContent]).toEqual([0, "The corpus has no papers yet."]);
    unmountAll();
    await opened({ ledgerAt: UNREADABLE });
    expect(alerted()).toContain("cannot read");
  });

  it("keeps working from the shared ledger fixture", () => {
    expect(ledgerAt("/api/corpus/ledger")).toEqual(summary());
  });
});
