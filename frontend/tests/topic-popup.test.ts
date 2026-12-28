import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { TopicGraph } from "@/api/generated/api/topic-graph";

import { unmountAll } from "./helpers";
import { articles, key, stubPage } from "./paper-dom";
import { button, chosen, click, popup, prepare, resize, settled, switchTo, topicsAt } from "./topics-dom";
import { ANOMALY, element, FACTORY, GRAPH, STANDARDS, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async (original) => (await import("./topics-fixture")).headless(original));

beforeEach(() => {
  stubPage();
  prepare();
});
afterEach(() => {
  unmountAll();
  vi.unstubAllGlobals();
});

const twin = GRAPH.topics.find((topic) => topic.label === TWIN)!;
const at = (view: string, more = "", graph?: TopicGraph) => topicsAt(`/corpus/topics/${view}?sel=${encodeURIComponent(TWIN)}${more}`, 1440, graph && (() => topicsServer(() => Promise.resolve(graph))));
const card = () => popup()!.querySelector("[data-topic-card]") as HTMLElement;
const body = () => popup()!.querySelector("[data-popup-body]") as HTMLElement;
const cells = () => [...popup()!.querySelectorAll("[data-papers-table] tbody tr")].map((row) => [...row.querySelectorAll("td")].map((cell) => cell.textContent!.trim()));
const actions = () => [...popup()!.querySelectorAll("[data-popup-actions] button")].map((found) => found.textContent?.trim());
const linked = () => [...popup()!.querySelectorAll("[data-linked] li")].map((row) => [...row.querySelectorAll("button")].map((found) => found.textContent!.trim()));
const reader = () => popup()?.querySelector("[data-reader-heading]") ?? null;
const esc = () => key(document.activeElement!, { key: "Escape" });

function sharing(): TopicGraph {
  const overlap = [{ label: STANDARDS, jaccard: 0.1, overlap_coeff: 0.5, shared: [FACTORY] }, { label: ANOMALY, jaccard: 0.2, overlap_coeff: 0.5, shared: ["sample_ml_anomaly_2023", FACTORY] }];
  return { ...GRAPH, topics: GRAPH.topics.map((topic) => (topic.label === TWIN ? { ...topic, linked: { ...topic.linked, overlap } } : topic)) };
}

describe("a topic's popup", () => {
  it("shows all its papers at once, in the stored order, by citekey and title, and none of the buttons that are gone", async () => {
    const { fetched } = await at("graph", `&pin=${encodeURIComponent(TWIN)}`);
    expect(chosen()).toBe(TWIN);
    expect(cells()).toEqual(twin.members.map((member) => [member.citekey, member.title]));
    expect([...popup()!.querySelectorAll("[data-papers-table] th")].map((head) => head.textContent)).toEqual(["Citekey", "Title"]);
    expect(card().firstElementChild!.textContent).toBe("seed · 5 papers · 4 linked topics");
    expect(actions()).toEqual(["Remove from graph", "Open in table"]);
    for (const gone of ["Pin", "Unpin", "Show papers", "Look around", "Open papers as nodes"]) expect(button(gone, popup()!)).toBeUndefined();
    expect(fetched.asks.some((ask) => ask.phrase)).toBe(false);
  });

  it.each([0, 1])("opens a paper from either cell of its row, and Esc leads back to the table where it was left, then closes: cell %i", async (cell) => {
    const { topics, router } = await at("table");
    const pressed = () => [...popup()!.querySelectorAll("[data-papers-table] tbody tr")].find((row) => row.textContent!.includes(FACTORY))!.querySelectorAll("button")[cell]!;
    body().scrollTop = 120;
    pressed().focus();
    await click(pressed());
    await vi.waitFor(() => expect(articles()).toHaveLength(3));
    expect(router.currentRoute.value.query).toEqual({ sel: TWIN, read: FACTORY });
    body().scrollTop = 0;
    esc();
    await vi.waitFor(() => expect(reader()).toBeNull());
    await settled();
    expect([cells().length, body().scrollTop, document.activeElement]).toEqual([5, 120, pressed()]);
    esc();
    await settled();
    expect([popup(), topics.settings.sel]).toEqual([null, null]);
  });

  it("closes both with ✕", async () => {
    const { topics } = await at("table");
    await click(popup()!.querySelector("[data-papers-table] button") as HTMLElement);
    await vi.waitFor(() => expect(reader()).not.toBeNull());
    await click(popup()!.querySelector('[aria-label="Close"]') as HTMLElement);
    expect([popup(), topics.settings.sel]).toEqual([null, null]);
  });

  it("shows the citekey alone of a paper with no title", async () => {
    await at("table", "", { ...GRAPH, topics: GRAPH.topics.map((topic) => ({ ...topic, members: topic.members.map((member) => ({ ...member, title: "" })) })) });
    expect(cells()[0]).toEqual([twin.members[0]!.citekey, ""]);
    expect(popup()!.querySelectorAll("[data-papers-table] tbody button")).toHaveLength(5);
  });

  it("shows six keywords of an emergent topic, and none of another", async () => {
    const { topics } = await topicsAt("/corpus/topics/table?sel=topic-0");
    expect(card().querySelector("[data-keywords]")!.textContent).toBe("Keywords: twin, synthetic, sample, state, digital, decision");
    topics.select(TWIN);
    await settled();
    expect(card().querySelector("[data-keywords]")).toBeNull();
  });

  it("adds the topic to the graph or takes it off, and closes", async () => {
    const { topics } = await at("graph", `&pin=${encodeURIComponent(ANOMALY)}`);
    await click(button("Add to graph", popup()!));
    expect([popup(), topics.settings.pins]).toEqual([null, [ANOMALY, TWIN]]);
    expect(element(`t:${TWIN}`).hasClass("chosen")).toBe(true);
    topics.select(TWIN);
    await settled();
    await click(button("Remove from graph", popup()!));
    expect([popup(), topics.settings.pins]).toEqual([null, [ANOMALY]]);
  });

  it("lists its linked topics, those sharing most papers first, each opening the topic or the link", async () => {
    const { topics } = await at("table", "", sharing());
    expect(linked()).toEqual([[ANOMALY, "2 in both"], [STANDARDS, "1 in both"], ["topic-0", "semantically near"], ["topic-1", "semantically near"]]);
    expect(popup()!.querySelector(`[aria-label="Closest papers: ${TWIN} and topic-0"]`)).not.toBeNull();
    await click(popup()!.querySelector(`[aria-label="Papers in both: ${TWIN} and ${ANOMALY}"]`) as HTMLElement);
    expect(chosen()).toBe(`${TWIN} and ${ANOMALY}`);
    topics.select(TWIN);
    await settled();
    await click(button("topic-0", popup()!));
    expect(chosen()).toBe("topic-0");
  });

  it.each([["&edges=overlap", [ANOMALY, STANDARDS]], ["&edges=semantic", [ANOMALY, STANDARDS, "topic-0", "topic-1"]], ["&origins=seed", [ANOMALY, STANDARDS]]])("lists those the filters keep: %s", async (more, labels) => {
    topicsServer();
    await topicsAt(`/corpus/topics/graph?pin=${encodeURIComponent(TWIN)}&sel=${encodeURIComponent(TWIN)}${more}`, 1440, () => topicsServer((origins) => Promise.resolve(origins ? { ...sharing(), topics: sharing().topics.filter((topic) => topic.origin === "seed") } : sharing())));
    expect(linked().map(([label]) => label).sort()).toEqual([...labels].sort());
  });

  it("reads as a theme or a bridge from the stored numbers, or says nothing where none are stored", async () => {
    const one = { ...twin, members: twin.members.slice(0, 1), analysis: undefined, roles: undefined, linked: { overlap: [], semantic: twin.linked.semantic.slice(0, 1) } };
    await at("table");
    expect(card().querySelector('[data-brokerage="semantic"]')?.textContent).toContain("Semantically near: reads as a theme");
    expect(card().querySelector('[data-brokerage="overlap"]')?.textContent).toContain("ego density—");
    unmountAll();
    await at("table", "", { ...GRAPH, topics: GRAPH.topics.map((topic) => (topic.label === TWIN ? (one as never) : topic)) });
    expect(card().querySelector("[data-brokerage]")).toBeNull();
    expect(card().firstElementChild!.textContent).toBe("seed · 1 paper · 1 linked topic");
    unmountAll();
    await at("table", "&edges=overlap");
    expect(popup()!.querySelector("[data-linked]")).toBeNull();
  });

  it("keeps the buttons in view while the papers scroll", async () => {
    await at("table");
    const bar = () => [...popup()!.querySelector("[data-popup-actions]")!.classList];
    expect(bar()).toContain("sticky");
    resize(390);
    await settled();
    expect(bar()).not.toContain("sticky");
    expect(bar().some((name) => name.startsWith("[@media(min-height:") && name.endsWith(":sticky"))).toBe(true);
  });

  it("offers no other view on the Path and Disagreements pages, which have none", async () => {
    const { router } = await at("path");
    expect(actions()).toEqual([]);
    await switchTo("table");
    expect(actions()).toEqual(["Open in graph"]);
    await router.push(`/corpus/topics/disagreements?sel=${encodeURIComponent(TWIN)}`);
    await settled();
    expect(actions()).toEqual([]);
  });
});
