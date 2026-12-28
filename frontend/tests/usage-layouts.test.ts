import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as corpusApi from "@/api/corpus";
import type { ContestedRow, DraftRow } from "@/api/generated/draft/dossier/discover";
import * as draftsApi from "@/api/drafts";
import * as topicsApi from "@/api/topics";
import UsageView from "@/usage/UsageView.vue";

import { items } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./paper-dom";
import { answer, hrefOf, hrefs, INTEROP, link, serveAnswers, SURVEY, SYNC, texts } from "./usage-data";

const STALENESS = "dt-overview/staleness-chapter";
const TITLE = "State Synchronisation Strategies for Operational Digital Twins";
const FIELD = "Interoperability Standards for Industrial Asset Models: a Field Guide";
const ASKED = `usage=paper=${SYNC}&ask=1`;

beforeEach(() => {
  localStorage.clear();
  vi.spyOn(draftsApi, "listDrafts").mockResolvedValue({ dossiers: [] } as never);
  vi.spyOn(corpusApi, "getLedger").mockResolvedValue(items(null, null));
  vi.spyOn(topicsApi, "getDraftUse").mockResolvedValue([]);
});

afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

async function resultsAt(at: string) {
  const mounted = await mountWithApp(UsageView, {}, at);
  await settle();
  await settle();
  return mounted;
}

function card(index: number): HTMLElement {
  return document.querySelectorAll<HTMLElement>("[data-usage-card]")[index]!;
}

describe("the paper answer", () => {
  it("shows one card per draft with its verdict, reason and claim", async () => {
    serveAnswers(answer("paper"));
    await resultsAt(`/corpus/usage?paper=${SYNC}&ask=1`);
    expect(document.querySelectorAll("[data-usage-card]")).toHaveLength(4);
    expect(texts("[data-usage-card] [data-pill]")).toEqual(["KEPT", "KEPT", "KEPT", "KEPT"]);
    expect(card(0).textContent).toContain("Why kept: the measured payoff of the chapter's central mechanism");
    expect(card(0).textContent).toContain("making the twin announce its own uncertainty measurably improved operator trust");
    expect(card(0).textContent).toContain("staleness-chapter.md");
  });

  it("links every citation, the evidence block and the support review", async () => {
    serveAnswers(answer("paper"));
    await resultsAt(`/corpus/usage?paper=${SYNC}&ask=1`);
    expect(texts("[data-usage-card]:first-child [data-cited] a")).toEqual(["§3.1 Motivation · line 12", "§Summary · line 79"]);
    expect(hrefs("[data-usage-card]:first-child [data-cited] a")[0]).toBe(`/drafts/${STALENESS}?line=12&key=${SYNC}&${ASKED}`);
    expect(hrefOf(link("Evidence block", card(0)))).toBe(`/drafts/${STALENESS}/-/dossier/evidence.md?key=${SYNC}&${ASKED}&line=13`);
    expect(hrefOf(link("Support review", card(0)))).toBe(`/drafts/${STALENESS}?step=checks&check=support&key=${SYNC}&${ASKED}`);
    expect(hrefOf(link(STALENESS, card(0)))).toBe(`/drafts/${STALENESS}?key=${SYNC}&${ASKED}`);
  });

  it("shows the paper beside the cards with its topics", async () => {
    serveAnswers(answer("paper", (payload) => (payload.rows[0]!.title = TITLE)));
    await resultsAt(`/corpus/usage?paper=${SYNC}&ask=1`);
    const side = document.querySelector<HTMLElement>("[data-usage-paper]")!;
    expect(side.querySelector("h2")!.textContent).toBe(TITLE);
    expect(side.textContent).toContain(SYNC);
    expect(hrefOf(link("Open in reader", side))).toBe(`/paper/${SYNC}`);
    expect(texts("[data-usage-paper] [data-topic]")).toEqual(["topic-0", "digital twin", "interoperability standards"]);
  });

  it("shows a rejection with its search and links its row", async () => {
    serveAnswers(answer("interop"));
    await resultsAt(`/corpus/usage?paper=${INTEROP}&ask=1`);
    expect(texts("[data-usage-card] [data-pill]")).toEqual(["KEPT", "REJECTED"]);
    expect(card(0).textContent).toContain("Rejected for “digital twin synchronisation staleness”: surfaced for this query but says nothing about staleness");
    expect(hrefs("[data-usage-card] a").filter((href) => href.includes("rejected.md"))).toEqual([`/drafts/${SURVEY}/-/dossier/rejected.md?key=${INTEROP}&usage=paper=${INTEROP}&ask=1&line=5`]);
    expect(document.querySelector("[data-usage-paper] h2")!.textContent).toBe(INTEROP);
  });

  it("names a draft with no file and links nothing into it", async () => {
    serveAnswers(answer("paper", (payload) => {
      payload.rows[0]!.path = null;
      payload.rows[0]!.in_ledger = false;
    }));
    await resultsAt(`/corpus/usage?paper=${SYNC}&ask=1`);
    expect(link(STALENESS, card(0))).toBeUndefined();
    expect(card(0).textContent).toContain(STALENESS);
    expect(card(0).querySelectorAll("[data-cited] a")).toHaveLength(0);
    expect(card(0).textContent).toContain("Not a parsed paper in your corpus: do not cite");
  });

  it("links no dossier file it does not know", async () => {
    serveAnswers(answer("paper", (payload) => (payload.rows[0]!.judgements[0]!.file = "notes.md")));
    await resultsAt(`/corpus/usage?paper=${SYNC}&ask=1`);
    expect(texts("[data-usage-card]:first-child [data-dossier] a")).toEqual(["Support review"]);
    expect(texts("[data-usage-card]:nth-child(2) [data-dossier] a")).toEqual(["Evidence block", "Support review"]);
  });

  it("shows no paper panel when no paper was asked", async () => {
    serveAnswers(answer("blank1"));
    await resultsAt("/corpus/usage?limit=1&ask=1");
    expect(document.querySelector("[data-usage-paper]")).toBeNull();
    expect(card(0).textContent).toContain("sample_dt_factory_2022");
  });
});

describe("the draft answer", () => {
  it("heads the table with the draft and its screens", async () => {
    serveAnswers(answer("draft"));
    await resultsAt(`/corpus/usage?draft=${SURVEY}&ask=1`);
    const usage = "usage=draft=dt-overview%2Fsurvey&ask=1";
    expect(document.querySelector("[data-usage-draft] h2")!.textContent).toBe(SURVEY);
    expect(["Open draft", "Dossier", "Checks"].map((label) => hrefOf(link(label)))).toEqual([`/drafts/${SURVEY}?${usage}`, `/drafts/${SURVEY}/-/dossier?${usage}`, `/drafts/${SURVEY}?step=checks&${usage}`]);
    expect(texts("[data-usage-draft] th")).toEqual(["Paper", "Verdict", "Cited in", "Dossier"]);
  });

  it("shows one row per paper with its verdict, sections and dossier rows", async () => {
    serveAnswers(answer<DraftRow>("draft", (payload) => Object.assign(payload.rows[4]!, { in_ledger: false, title: FIELD })));
    await resultsAt(`/corpus/usage?draft=${SURVEY}&ask=1`);
    const rows = document.querySelectorAll<HTMLElement>("[data-usage-draft] tbody tr");
    expect(rows).toHaveLength(5);
    expect(rows[2]!.textContent).toContain(SYNC);
    expect(texts("[data-usage-draft] tbody tr:nth-child(3) [data-cited] a")).toEqual(["§2. Keeping the twin true · line 22", "§2. Keeping the twin true · line 31", "§6. Conclusion · line 84"]);
    expect(texts("[data-usage-draft] tbody tr:nth-child(5) [data-pill]")).toEqual(["KEPT", "REJECTED"]);
    expect(rows[4]!.textContent).toContain("Rejected for “digital twin synchronisation staleness”: surfaced for this query");
    expect(rows[4]!.textContent).toContain("Not a parsed paper in your corpus: do not cite");
    expect(rows[4]!.querySelector("td")!.firstElementChild!.textContent).toBe(FIELD);
    expect(rows[2]!.textContent).not.toContain("Not parsed");
    expect(texts("[data-usage-draft] tbody tr:nth-child(5) [data-dossier] a")).toEqual(["Evidence block", "Rejected row"]);
  });

  it("heads each draft of a grouping by draft, and links nothing into a draft with no file", async () => {
    serveAnswers(answer<DraftRow>("draft", (payload) => {
      payload.rows[3]!.draft = STALENESS;
      payload.rows[4]!.draft = STALENESS;
      for (const row of payload.rows.slice(3)) row.path = null;
    }));
    await resultsAt("/corpus/usage?group=draft&ask=1");
    expect(texts("[data-usage-draft] h2")).toEqual([SURVEY, STALENESS]);
    const second = document.querySelectorAll<HTMLElement>("[data-usage-draft]")[1]!;
    expect(link("Open draft", second)).toBeUndefined();
    expect(second.querySelectorAll("[data-cited] a")).toHaveLength(0);
    expect(link("Dossier", second)).toBeDefined();
  });
});

describe("the contested answer", () => {
  it("sets the kept side beside the rejected side", async () => {
    serveAnswers(answer<ContestedRow>("contested", (payload) => (payload.rows[0]!.title = FIELD)));
    await resultsAt("/corpus/usage?verdict=contested&ask=1");
    expect(texts("[data-usage-contested] header > *").slice(0, 2)).toEqual([FIELD, INTEROP]);
    const paper = document.querySelector<HTMLElement>("[data-usage-contested]")!;
    expect(paper.textContent).toContain(`Contested within one draft: ${SURVEY}`);
    const kept = paper.querySelector<HTMLElement>("[data-side=kept]")!;
    const rejected = paper.querySelector<HTMLElement>("[data-side=rejected]")!;
    expect(kept.textContent).toContain("Why kept: the integration theme; why pilots die");
    expect(kept.textContent).toContain("a shared asset-model registry with named owners");
    expect(texts("[data-side=kept] a")).toEqual([SURVEY, "§4. Integrating with everything else · line 58", "§6. Conclusion · line 84", "Evidence block"]);
    expect(rejected.textContent).toContain("For the search: digital twin synchronisation staleness");
    expect(rejected.textContent).toContain("surfaced for this query but says nothing about staleness");
    expect(texts("[data-side=rejected] a")).toEqual([SURVEY, "Rejected row", "Retrieval log"]);
    expect(hrefs("[data-side=rejected] a")[2]).toBe(`/drafts/${SURVEY}/-/dossier/retrieval.md?key=${INTEROP}&usage=verdict=contested&ask=1`);
  });

  it("keeps the payload's order and names a disagreement across drafts", async () => {
    serveAnswers(answer<ContestedRow>("contested", (payload) => {
      const other = structuredClone(payload.rows[0]!);
      other.citekey = SYNC;
      other.across_drafts = true;
      other.kept[0]!.path = null;
      other.rejected[0]!.path = null;
      payload.rows.unshift(other);
    }));
    await resultsAt("/corpus/usage?verdict=contested&ask=1");
    const papers = document.querySelectorAll<HTMLElement>("[data-usage-contested]");
    expect([...papers].map((paper) => paper.querySelector("h2")!.textContent)).toEqual([SYNC, INTEROP]);
    expect(papers[0]!.textContent).toContain("Contested across drafts");
    expect(link(SURVEY, papers[0]!)).toBeUndefined();
    expect(texts("[data-usage-contested]:first-child [data-side=rejected] a")).toEqual(["Rejected row", "Retrieval log"]);
  });
});
