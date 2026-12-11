import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import * as draftsApi from "@/api/drafts";
import * as corpusApi from "@/api/corpus";
import * as topicsApi from "@/api/topics";
import UsageView from "@/usage/UsageView.vue";

import { items } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./paper-dom";
import { answer, hrefOf, link, serveAnswers, SURVEY, SYNC, texts } from "./usage-data";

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

function remove(label: string): HTMLButtonElement {
  return document.querySelector<HTMLButtonElement>(`[data-chip] button[aria-label="${label}"]`)!;
}

describe("the Usage answer's top bar", () => {
  it("asks the question in the route and shows a chip per filter", async () => {
    const spy = serveAnswers(answer("paper"));
    await resultsAt(`/corpus/usage?paper=${SYNC}&ask=1`);
    expect(spy).toHaveBeenCalledWith({ paper: SYNC, limit: 20 });
    expect(texts("[data-chip]")).toEqual([`Paper: ${SYNC} ✕`, "Draft: all", "Topic: all", "Verdict: any", "Group by: paper"]);
    expect(document.querySelector("[data-usage-form]")).toBeNull();
  });

  it("shows text and grouping chips that can be removed when the question set them", async () => {
    serveAnswers(answer("draft"));
    await resultsAt(`/corpus/usage?draft=${SURVEY}&q=drift&group=draft&verdict=kept&ask=1`);
    expect(texts("[data-chip]")).toEqual([`Draft: ${SURVEY} ✕`, "Verdict: kept ✕", "Text: drift ✕", "Group by: draft ✕", "Paper: all", "Topic: all"]);
  });

  it("drops one filter on its ✕ and asks again, keeping the answer shown", async () => {
    const spy = serveAnswers(answer("paper"), answer("blank1"));
    const { router } = await resultsAt(`/corpus/usage?paper=${SYNC}&ask=1`);
    remove("Remove the paper filter").click();
    await settle();
    await settle();
    expect(router.currentRoute.value.query).toEqual({ ask: "1" });
    expect(spy).toHaveBeenLastCalledWith({ limit: 20 });
    expect(document.body.textContent).toContain("showing 1 of 14");
  });

  it("goes back to the filled form on ← Discover", async () => {
    serveAnswers(answer("paper"));
    const { router } = await resultsAt(`/corpus/usage?paper=${SYNC}&limit=5&ask=1`);
    link("← Discover").click();
    await settle();
    expect(router.currentRoute.value.query).toEqual({ paper: SYNC, limit: "5" });
    expect(document.querySelector<HTMLInputElement>("#usage-paper")!.value).toBe(SYNC);
  });

  it("sums up the answer from the payload's summary", async () => {
    serveAnswers(answer("paper"));
    await resultsAt(`/corpus/usage?paper=${SYNC}&ask=1`);
    expect(texts("[data-usage-summary]")).toEqual(["4 drafts · 4 kept · 0 rejected · 7 citations"]);
    expect(document.body.textContent).not.toContain("showing");
  });

  it("says how much of a cut answer it shows", async () => {
    serveAnswers(answer("blank1", (payload) => (payload.summary = { ...payload.summary, drafts: 1, citations: 1 })));
    await resultsAt("/corpus/usage?limit=1&ask=1");
    expect(texts("[data-usage-summary]")).toEqual(["1 draft · 14 kept · 1 rejected · 1 citation · showing 1 of 14"]);
  });

  it("says in the server's words that no draft mentions a paper", async () => {
    const message = "No dossier or draft mentions sample_ml_anomaly_2023. Search the dossiers' text with `python -m chitragupta.draft dossier discover \"<text>\"`.";
    serveAnswers(new Refusal("404", message, { reason: "not_found", message, exit_code: 1 }));
    await resultsAt("/corpus/usage?paper=sample_ml_anomaly_2023&ask=1");
    expect(document.querySelector("[data-usage-missing]")!.textContent).toBe(message);
    expect(texts("[data-chip]")[0]).toBe("Paper: sample_ml_anomaly_2023 ✕");
  });

  it("names the closest labels when no topic matches", async () => {
    const message = "No topic label matches 'digitl'. Closest: digital twin, interoperability standards, topic-1, topic-0, anomaly detection. List them all with `python -m chitragupta.draft dossier discover --topics`.";
    serveAnswers(new Refusal("404", message, { reason: "not_found", message, exit_code: 1 }));
    await resultsAt("/corpus/usage?topic=digitl&ask=1");
    expect(document.querySelector("[data-usage-missing]")!.textContent).toBe(message);
    expect(document.body.textContent).not.toContain("Not used in any draft");
  });

  it("shows any other refusal as a problem", async () => {
    serveAnswers(new Refusal("no answer"));
    await resultsAt(`/corpus/usage?paper=${SYNC}&ask=1`);
    expect(document.querySelector("[role=alert]")?.textContent).toBeTruthy();
    expect(document.body.textContent).not.toContain("Not used in any draft");
  });

  it("counts the dossier blocks that could not be read", async () => {
    serveAnswers(answer("paper", (payload) => (payload.gaps = [{ draft: SURVEY, file: "evidence.md", line: 9, why: "no claim" }, { draft: SURVEY, file: "evidence.md", line: 15, why: "no claim" }])));
    await resultsAt(`/corpus/usage?paper=${SYNC}&ask=1`);
    expect(document.body.textContent).toContain("2 dossier blocks could not be read");
  });

  it("keeps the last question's answer when an older one arrives late", async () => {
    let late: (value: unknown) => void = () => undefined;
    const spy = serveAnswers();
    spy.mockImplementationOnce(() => new Promise((resolve) => (late = resolve as never))).mockResolvedValueOnce(answer("blank1"));
    const { router } = await resultsAt(`/corpus/usage?paper=${SYNC}&ask=1`);
    await router.replace({ path: "/corpus/usage", query: { ask: "1" } });
    await settle();
    late(answer("paper"));
    await settle();
    expect(document.body.textContent).toContain("showing 1 of 14");
  });

  it("drops a refusal for a question no longer asked", async () => {
    let late: (error: unknown) => void = () => undefined;
    const spy = serveAnswers();
    spy.mockImplementationOnce(() => new Promise((_, reject) => (late = reject))).mockResolvedValueOnce(answer("blank1"));
    const { router } = await resultsAt(`/corpus/usage?paper=${SYNC}&ask=1`);
    await router.replace({ path: "/corpus/usage", query: { ask: "1" } });
    await settle();
    late(new Refusal("no answer"));
    await settle();
    expect(document.querySelector("[role=alert]")).toBeNull();
    expect(document.body.textContent).toContain("showing 1 of 14");
  });

  it("passes on the payload's note when the filters leave nothing", async () => {
    serveAnswers(answer("empty"));
    await resultsAt(`/corpus/usage?paper=${SYNC}&verdict=rejected&ask=1`);
    expect(document.body.textContent).toContain("No dossier row or draft citation matches every filter given.");
    expect(texts("[data-usage-summary]")).toEqual(["0 drafts · 0 kept · 0 rejected · 0 citations"]);
  });

  it("finds wording across the dossiers", async () => {
    serveAnswers(answer("find"));
    await resultsAt("/corpus/usage?q=mistrust&ask=1");
    expect(texts("[data-usage-find] li")[0]).toContain("explicit staleness marking roughly halved operator mistrust incidents");
    expect(hrefOf(link("dt-overview/staleness-tutorial"))).toContain("/drafts/dt-overview/staleness-tutorial?key=sample_dt_sync_2023");
  });
});
