import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import type { DiscoverClusters, DiscoverPath } from "@/api/generated/corpus/discover";
import * as topicsApi from "@/api/topics";

import { unmountAll } from "./helpers";
import { click, popup, prepare, settled, switchTo, topicsAt } from "./topics-dom";
import { ANOMALY, answerFor, DATA, GRAPH, last, STANDARDS, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async () => {
  const { FakeCy: Fake } = await import("./topics-fixture");
  return { default: (options: { style: unknown }) => new Fake(options) };
});

beforeEach(prepare);
afterEach(() => unmountAll());

const PAIR = `pin=${encodeURIComponent(TWIN)}&pin=${encodeURIComponent(STANDARDS)}`;

function asks(): string[] {
  return [...document.querySelectorAll("[data-pair-row] [data-ask]")].map((found) => found.getAttribute("data-ask") as string);
}

function answer(): HTMLElement {
  return document.querySelector("[data-answer-card]") as HTMLElement;
}

async function ask(name: string) {
  await click(document.querySelector(`[data-ask="${name}"]`) as HTMLElement);
}

function serving(change: (ask: Parameters<typeof answerFor>[0]) => unknown) {
  return () => {
    vi.spyOn(topicsApi, "getTopicGraph").mockImplementation((origins) => Promise.resolve(origins === "seed" ? { ...GRAPH, topics: GRAPH.topics.filter((topic) => topic.origin === "seed") } : GRAPH));
    const spied = vi.spyOn(topicsApi, "discover").mockImplementation((asked) => Promise.resolve((change(asked) ?? answerFor(asked)) as never));
    return { asks: [], asked: spied } as never;
  };
}

describe("the pair row", () => {
  it("offers the two paths and Why no edge in the Path view only, for exactly two pins, a path only for a drawn family", async () => {
    await topicsAt(`/corpus/topics/table?${PAIR}`);
    expect(asks()).toEqual([]);
    expect(document.querySelector("#topic-hops")).not.toBeNull();
    unmountAll();
    const { topics } = await topicsAt(`/corpus/topics/path?pin=${encodeURIComponent(TWIN)}`);
    expect(document.querySelector("#topic-hops")).toBeNull();
    expect(asks()).toEqual([]);
    topics.togglePin(STANDARDS);
    await new Promise((done) => setTimeout(done));
    await settled();
    expect(asks()).toEqual(["path-overlap", "path-semantic", "why"]);
    expect(document.querySelector("[data-path-hint]")?.textContent).toBe("Choose what to ask about the pair.");
    unmountAll();
    await topicsAt(`/corpus/topics/path?${PAIR}&edges=semantic`);
    expect(asks()).toEqual(["path-semantic", "why"]);
  });
});

describe("a path between the two pins", () => {
  it("lists every hop with its evidence, asked of the whole graph whatever the Nodes choice", async () => {
    const { fetched } = await topicsAt(`/corpus/topics/path?${PAIR}`);
    await ask("path-semantic");
    expect(answer().closest("[data-popup-view]")).not.toBeNull();
    expect(popup()).toBeNull();
    expect(fetched.asks.at(-1)).toEqual({ path: [TWIN, STANDARDS], family: "semantic" });
    expect(answer().querySelector("h3")?.textContent).toBe("Path over semantic nearness");
    const hop = answer().querySelector("[data-path-hops] li") as HTMLElement;
    expect(hop.textContent).toContain(`${TWIN} → ${STANDARDS} (0.88)`);
    expect([...hop.querySelectorAll("a")].map((link) => link.getAttribute("href"))).toEqual(["#/paper/sample_dt_sync_2023", "#/paper/sample_dt_sync_2023"]);
    expect(answer().textContent).toContain("1 hop, each with its evidence");
    expect(document.querySelector('[data-ask="path-semantic"]')?.getAttribute("aria-pressed")).toBe("true");
  });

  it("says when there is none, and that this is an answer", async () => {
    await topicsAt(`/corpus/topics/table?pin=${encodeURIComponent(TWIN)}&pin=${encodeURIComponent(ANOMALY)}&ask=path-overlap`);
    expect(answer().querySelector("[data-no-path]")?.textContent).toBe(`No path over shared papers between ${TWIN} and ${ANOMALY}. That is an answer.`);
  });

  it("marks a hop that leaves the Nodes filter, since the walk spans the whole graph", async () => {
    const through: DiscoverPath = {
      ...(DATA.pathSemantic as DiscoverPath),
      hops: [
        { a: TWIN, b: "topic-0", family: "semantic", strength: 0.76, index: 0, evidence: ["sample_dt_overview_2024"] },
        { a: "topic-0", b: STANDARDS, family: "semantic", strength: 0.7, index: 1, evidence: [] },
      ],
    };
    const { fetched } = await topicsAt(`/corpus/topics/table?${PAIR}&origins=seed&ask=path-semantic`, 1440, serving((asked) => (asked.path ? through : undefined)));
    expect(fetched.asked).toHaveBeenCalledWith({ path: [TWIN, STANDARDS], family: "semantic" });
    expect(answer().querySelectorAll("[data-outside]")).toHaveLength(2);
    expect(answer().textContent).toContain("2 hops");
  });
});

describe("why there is no edge", () => {
  it("says the core's sentence for the stored refusal", async () => {
    const { fetched } = await topicsAt(`/corpus/topics/path?pin=${encodeURIComponent(TWIN)}&pin=${encodeURIComponent(ANOMALY)}&origins=seed`, 1440, serving(() => undefined));
    await ask("why");
    expect(fetched.asked).toHaveBeenLastCalledWith({ why: [TWIN, ANOMALY], origins: "seed" });
    expect(answer().querySelector("h3")?.textContent).toBe("Why no edge?");
    expect(answer().querySelector("[data-says]")?.textContent).toBe((DATA.why as { says: string }).says);
    expect(answer().textContent).toContain("withheld-chance");
  });
});

describe("the disagreement grid", () => {
  it("lists where the stored partitions split, and asks again at a new inflation only on release", async () => {
    const { fetched, router } = await topicsAt("/corpus/topics/disagreements");
    expect(router.currentRoute.value.fullPath).toBe("/corpus/topics/disagreements?ask=grid");
    expect(fetched.asks.at(-1)).toEqual({ clusters: "true", inflation: "2.0", origins: undefined });
    expect(answer().closest("[data-popup-view]")).not.toBeNull();
    expect(popup()).toBeNull();
    expect(answer().querySelectorAll("[data-semantic-only] li")).toHaveLength((DATA.clusters as DiscoverClusters).semantic_only.length);
    expect(answer().querySelector("[data-overlap-only]")?.textContent).toContain("None.");
    const said = [...answer().querySelectorAll("[data-semantic-only] li")].map((row) => row.textContent);
    expect(said).toEqual(expect.arrayContaining(["topic-0 · topic-1 (no shared papers at all)", "anomaly detection · interoperability standards (1 shared paper)"]));
    const slider = answer().querySelector("#topic-inflation") as HTMLInputElement;
    slider.value = "1.5";
    slider.dispatchEvent(new Event("input"));
    await settled();
    expect(answer().querySelector("output")?.textContent).toBe("1.5");
    expect(fetched.asks.at(-1)?.inflation).toBe("2.0");
    slider.dispatchEvent(new Event("change"));
    await settled();
    expect(fetched.asks.at(-1)).toEqual({ clusters: "true", inflation: "1.5", origins: undefined });
    expect(answer().textContent).toContain("at inflation 1.5");
  });

  it("lists a pair that shares papers but splits, and says how many pairs the cap left out", async () => {
    const pair = { a: TWIN, b: ANOMALY, shared: 2 };
    let dropped = 1;
    const shaped = () => ({ ...(DATA.clusters as DiscoverClusters), semantic_only: [], overlap_only: [pair], dropped });
    const { topics } = await topicsAt("/corpus/topics/table?ask=grid", 1440, serving((asked) => (asked.clusters ? shaped() : undefined)));
    expect(answer().querySelector("[data-semantic-only]")?.textContent).toContain("None.");
    expect(answer().querySelector("[data-overlap-only]")?.textContent).toContain(`${TWIN} · ${ANOMALY} (2 shared papers)`);
    expect(answer().textContent).toContain("1 more pair is not listed");
    dropped = 3;
    topics.setInflation(3);
    await settled();
    expect(answer().textContent).toContain("3 more pairs are not listed");
  });

  it("says while it asks, why it failed, and when the server is silent", async () => {
    let fail: (error: Error) => void = () => {};
    const { topics } = await topicsAt("/corpus/topics/table?ask=grid", 1440, serving((asked) => (asked.clusters ? new Promise((_, reject) => (fail = reject)) : undefined)));
    expect(answer().textContent).toContain("Asking the core");
    fail(new Refusal("404", "", { reason: "not_found", message: "The artefact stores no partition", exit_code: 1 }));
    await settled();
    expect(answer().textContent).toContain("The artefact stores no partition");
    vi.spyOn(topicsApi, "discover").mockRejectedValue(new Refusal("no answer"));
    topics.setInflation(3);
    await settled();
    expect(answer().textContent).toContain("The server is not answering.");
    vi.spyOn(topicsApi, "discover").mockImplementation((asked) => Promise.resolve(answerFor(asked)));
    await click([...answer().querySelectorAll("button")].find((found) => found.textContent!.trim() === "Try again")!);
    expect(answer().querySelector("[data-semantic-only]")).not.toBeNull();
  });

  it("shows in the popup where an old link asks for it in the table, and goes when the menu leaves the Disagreements view", async () => {
    const { topics } = await topicsAt("/corpus/topics/table?ask=grid");
    expect(answer().closest("[data-detail-popup]")).not.toBeNull();
    await switchTo("disagreements");
    expect(answer().closest("[data-popup-view]")).not.toBeNull();
    await switchTo("table");
    expect(topics.settings.answer).toBeNull();
    expect(answer()).toBeNull();
    expect(last()).toBeUndefined();
  });
});
