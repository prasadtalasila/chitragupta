import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as corpusApi from "@/api/corpus";
import type { TopicRow, TopicsRow } from "@/api/generated/draft/dossier/discover";
import * as draftsApi from "@/api/drafts";
import * as topicsApi from "@/api/topics";
import UsageView from "@/usage/UsageView.vue";

import { items } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./paper-dom";
import { answer, hrefs, INTEROP, serveAnswers, SURVEY, texts } from "./usage-data";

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

function toggle(label: string): HTMLButtonElement {
  return [...document.querySelectorAll<HTMLButtonElement>("[data-topic-row] button")].find((found) => found.textContent?.includes(label)) as HTMLButtonElement;
}

describe("the topic answer", () => {
  it("shows one row per topic with its counts and a bar of used, rejected and unused", async () => {
    serveAnswers(answer<TopicsRow>("topics", (payload) => Object.assign(payload.rows[1]!, { used: 1, rejected: 1, unused: 0 })));
    await resultsAt("/corpus/usage?group=topic&ask=1");
    expect(texts("[data-topic-row] [data-topic-name]")).toEqual(["topic-0", "topic-1", "digital twin", "anomaly detection", "interoperability standards"]);
    expect(texts("[data-topic-row]:nth-child(2) [data-counts]")).toEqual(["1 · 1 · 0"]);
    const segments = [...document.querySelectorAll<HTMLElement>("[data-topic-row]:nth-child(2) [data-segment]")];
    expect(segments.map((found) => [found.dataset.segment, found.style.flexGrow])).toEqual([["used", "1"], ["rejected", "1"], ["unused", "0"]]);
    expect(texts("[data-topic-row]:nth-child(3) [data-members]")).toEqual(["5"]);
    expect(texts("[data-topics-legend] [data-swatch]")).toEqual(["used", "rejected only", "unused"]);
    expect(document.querySelector("[data-topics-legend]")!.textContent).toContain("Blue chip: draft kept it. Orange chip: draft rejected it. Each chip opens that draft at the paper.");
    expect(document.querySelector("[data-open-topics]")).toBeNull();
  });

  it("asks for a topic's papers on expanding it, keeping the other filters", async () => {
    const spy = serveAnswers(answer("topics"), answer<TopicRow>("topic", (payload) => (payload.rows[4]!.kept[0]!.path = null)));
    await resultsAt(`/corpus/usage?group=topic&draft=${SURVEY}&ask=1`);
    toggle("digital twin").click();
    await settle();
    expect(spy).toHaveBeenLastCalledWith({ draft: SURVEY, group: "topic", topic: "digital twin", limit: 20 });
    expect(toggle("digital twin").getAttribute("aria-expanded")).toBe("true");
    expect(hrefs("[data-open-topics]")).toEqual(["/corpus/topics/table?sel=digital+twin"]);
    expect(texts("[data-open-topics]")).toEqual(["Open in Topics"]);
    expect(texts("[data-member] [data-citekey]")).toEqual(["sample_dt_overview_2024", "sample_dt_factory_2022", "sample_dt_sync_2023", "sample_ml_anomaly_2023", INTEROP]);
    expect(texts("[data-member]:first-child [data-score]")).toEqual(["0.55"]);
    expect(texts("[data-member]:last-child [data-verdict]")).toEqual([SURVEY, `${SURVEY} (rejected)`]);
    expect([...document.querySelectorAll<HTMLElement>("[data-member]:last-child [data-verdict]")].map((found) => [found.tagName, found.dataset.verdict])).toEqual([["SPAN", "kept"], ["A", "rejected"]]);
    expect(hrefs("[data-member]:last-child a[data-verdict]")).toEqual([`/drafts/${SURVEY}?key=${INTEROP}&usage=draft=dt-overview%2Fsurvey&group=topic&ask=1`]);
    toggle("digital twin").click();
    await settle();
    expect(document.querySelector("[data-member]")).toBeNull();
    expect(spy).toHaveBeenCalledTimes(2);
  });

  it("lists a topic's papers straight away when the question named the topic", async () => {
    serveAnswers(answer("topic"));
    await resultsAt("/corpus/usage?topic=digital%20twin&group=topic&ask=1");
    expect(document.querySelectorAll("[data-member]")).toHaveLength(5);
    expect(document.querySelector("[data-topic-row]")).toBeNull();
  });

  it("says why a topic's papers could not be read, and waits for one still coming", async () => {
    const spy = serveAnswers(answer("topics"), new Error("boom"));
    spy.mockReturnValueOnce(new Promise(() => undefined));
    await resultsAt("/corpus/usage?group=topic&ask=1");
    toggle("topic-0").click();
    await settle();
    expect(document.querySelector("[data-layout=topics] [role=alert]")?.textContent).toBe("The list could not load (boom).");
    toggle("topic-1").click();
    await settle();
    expect(document.querySelector("[data-layout=topics] [role=alert]")).toBeNull();
    expect(document.querySelector("[data-layout=topics]")!.textContent).toContain("Loading the topic's papers…");
  });
});
