import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import type { DiscoverHops, DiscoverPayload, DiscoverTopic } from "@/api/generated/corpus/discover";
import type { Ask } from "@/api/topics";
import * as topicsApi from "@/api/topics";

import { unmountAll } from "./helpers";
import { articles, stubPage } from "./paper-dom";
import { button, chosen, click, popup, prepare, resize, settled, switchTo, topicsAt } from "./topics-dom";
import { ANOMALY, answerFor, DATA, FACTORY, GRAPH, STANDARDS, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async () => {
  const { FakeCy: Fake } = await import("./topics-fixture");
  return { default: (options: { style: unknown }) => new Fake(options) };
});

beforeEach(() => {
  stubPage();
  prepare();
});
afterEach(() => {
  unmountAll();
  vi.unstubAllGlobals();
});

const at = (view: string, more = "") => topicsAt(`/corpus/topics/${view}?sel=${encodeURIComponent(TWIN)}${more}`);
const inside = (name: string) => button(name, popup()!);
const body = () => popup()!.querySelector("[data-popup-body]") as HTMLElement;
const section = (id: string) => popup()!.querySelector<HTMLElement>(`#${id}`);
const items = (list: Element | null) => [...(list?.querySelectorAll("li") ?? [])].map((item) => [...item.children].map((part) => part.textContent?.trim()));
const actions = () => [...popup()!.querySelectorAll("[data-popup-actions] button")].map((found) => found.textContent?.trim());
const expanded = () => ["Show papers", "Look around"].map((name) => inside(name).getAttribute("aria-expanded"));

const view = DATA.topic[TWIN] as DiscoverTopic;
const LINKED: DiscoverTopic = {
  ...view,
  linked: {
    overlap: [
      { label: ANOMALY, jaccard: 0.2, overlap_coeff: 0.5, shared: ["sample_ml_anomaly_2023", FACTORY] },
      { label: STANDARDS, jaccard: 0.1, overlap_coeff: 0.5, shared: [FACTORY] },
    ],
    semantic: [
      { label: ANOMALY, similarity: 0.6, bridge: [] },
      { label: "topic-0", similarity: 0.7, bridge: [] },
    ],
  },
};

const RINGS = [
  { hop: 1, topics: [ANOMALY, STANDARDS, "topic-0"].map((label) => ({ label, via: "semantic" })) },
  { hop: 2, topics: [{ label: "topic-1" }] },
];

function rings(ask: Ask): DiscoverHops {
  const near = ask.family === "overlap" ? RINGS[0]!.topics.slice(0, 2) : ask.family === "semantic" ? [RINGS[0]!.topics[0]!, RINGS[0]!.topics[2]!] : RINGS[0]!.topics;
  return { ...(DATA.hops[TWIN] as DiscoverHops), rings: [{ hop: 1, topics: near }, RINGS[1]!].slice(0, Number(ask.hops)) };
}

function serve(hops: (ask: Ask) => Promise<DiscoverPayload> = (ask) => Promise.resolve(rings(ask))) {
  return vi.spyOn(topicsApi, "discover").mockImplementation((ask) => (ask.hops ? hops(ask) : Promise.resolve(ask.phrase === TWIN ? LINKED : answerFor(ask))));
}

describe("a topic's popup", () => {
  it("opens with the three buttons and neither list", async () => {
    const { fetched } = await at("graph");
    expect(chosen()).toBe(TWIN);
    expect(actions()).toEqual(["Show papers", "Look around", "Open in table"]);
    expect(expanded()).toEqual(["false", "false"]);
    expect([section("topic-papers"), section("topic-around")]).toEqual([null, null]);
    expect(fetched.asks.some((ask) => ask.hops)).toBe(false);
    expect(popup()!.querySelector("[data-topic-card]")!.firstElementChild!.textContent).toBe("seed · 5 papers · 4 linked topics");
  });

  it("Show papers and Look around open in the popup, one at a time, and close on a second press", async () => {
    await at("table");
    body().scrollTop = 90;
    await click(inside("Show papers"));
    expect(body().scrollTop).toBe(0);
    expect(expanded()).toEqual(["true", "false"]);
    expect(section(inside("Show papers").getAttribute("aria-controls")!)).toBe(section("topic-papers"));
    await click(inside("Look around"));
    expect(expanded()).toEqual(["false", "true"]);
    expect(section("topic-papers")).toBeNull();
    expect(section(inside("Look around").getAttribute("aria-controls")!)).not.toBeNull();
    await click(inside("Look around"));
    expect([...expanded(), section("topic-around")]).toEqual(["false", "false", null]);
  });

  it("a paper's title opens it in the popup, and the way back leads to the list where it was left", async () => {
    const { router } = await at("table");
    await click(inside("Show papers"));
    const [, factory] = items(section("topic-papers"));
    expect(factory).toEqual(["A Digital Twin on the Factory Floor: an Eighteen-Month Case Study", FACTORY]);
    body().scrollTop = 120;
    const title = inside(factory![0]!);
    title.focus();
    await click(title);
    await vi.waitFor(() => expect(articles()).toHaveLength(3));
    expect(router.currentRoute.value.query).toEqual({ sel: TWIN, read: FACTORY });
    body().scrollTop = 0;
    inside("‹ Details").click();
    await vi.waitFor(() => expect(popup()!.querySelector("[data-reader-heading]")).toBeNull());
    await settled();
    expect([section("topic-papers") !== null, body().scrollTop, document.activeElement]).toEqual([true, 120, inside(factory![0]!)]);
  });

  it("starts at the top for the topic chosen while a paper was read", async () => {
    const { topics } = await at("table");
    body().scrollTop = 120;
    await click(inside("Show papers"));
    body().scrollTop = 120;
    await click(inside("Digital Twins: Definitions, Distinctions, and a Short Taxonomy"));
    topics.select(ANOMALY);
    await settled();
    expect([chosen(), body().scrollTop, topics.section]).toEqual([ANOMALY, 0, null]);
  });

  it("shows the citekey of a paper with no title, once", async () => {
    const untitled = { ...GRAPH, topics: GRAPH.topics.map((topic) => ({ ...topic, members: topic.members.map((member) => ({ ...member, title: "" })) })) };
    await topicsAt(`/corpus/topics/table?sel=${encodeURIComponent(TWIN)}`, 1440, () => topicsServer(() => Promise.resolve(untitled)));
    await click(inside("Show papers"));
    expect(items(section("topic-papers"))[1]).toEqual([FACTORY]);
  });

  it("Look around lists the core's rings and asks again for 2 steps", async () => {
    await at("graph");
    const asked = serve();
    await click(inside("Look around"));
    expect(asked).toHaveBeenLastCalledWith({ phrase: TWIN, hops: "1", family: undefined, origins: undefined });
    expect([inside("1 step"), inside("2 steps")].map((found) => found.getAttribute("aria-pressed"))).toEqual(["true", "false"]);
    expect(section("topic-around")!.querySelector("h3")).toBeNull();
    await click(inside("2 steps"));
    expect(asked).toHaveBeenLastCalledWith({ phrase: TWIN, hops: "2", family: undefined, origins: undefined });
    expect(asked.mock.calls.filter(([ask]) => ask.hops)).toHaveLength(2);
    expect(section("topic-around")!.querySelector("h3")?.textContent).toBe("2 steps away");
    expect(items(section("topic-around")!.querySelectorAll("ul")[1]!)).toEqual([["topic-1"]]);
    await click(inside("1 step"));
    expect(section("topic-around")!.querySelectorAll("ul")).toHaveLength(1);
  });

  it.each([
    ["", [[ANOMALY, "shares 2 papers · close in meaning"], [STANDARDS, "shares 1 paper"], ["topic-0", "close in meaning"]], 3],
    ["&edges=overlap", [[ANOMALY, "shares 2 papers"], [STANDARDS, "shares 1 paper"]], 2],
    ["&edges=semantic", [[ANOMALY, "close in meaning"], ["topic-0", "close in meaning"]], 2],
  ])("says how each topic one step away is linked, by the Edges choice %s", async (edges, listed, count) => {
    topicsServer();
    serve();
    await topicsAt(`/corpus/topics/table?sel=${encodeURIComponent(TWIN)}${edges}`, 1440, () => ({ asks: [] }) as never);
    expect(popup()!.querySelector("[data-topic-card]")!.firstElementChild!.textContent).toContain(`${count} linked topics`);
    await click(inside("Look around"));
    expect(items(section("topic-around"))).toEqual(listed);
  });

  it("says when no topic is linked, or none is two steps away", async () => {
    await at("table");
    const asked = serve((ask) => Promise.resolve({ ...rings(ask), rings: [] } as DiscoverPayload));
    await click(inside("Look around"));
    const said = () => section("topic-around")!.querySelector('[role="status"]')?.textContent;
    expect(said()).toBe("No topic is linked to this one.");
    await click(inside("2 steps"));
    expect(section("topic-around")!.textContent).not.toContain("2 steps away");
    asked.mockImplementation((ask) => Promise.resolve(rings({ ...ask, hops: "1" })));
    await click(inside("1 step"));
    await click(inside("2 steps"));
    expect(said()).toBe("No topic is 2 steps away.");
  });

  it("says while it looks around, and why it could not, with Try again", async () => {
    await at("table");
    let fail: (error: Error) => void = () => {};
    serve(() => new Promise((_, reject) => (fail = reject)));
    await click(inside("Look around"));
    const said = () => section("topic-around")!.querySelector('[role="status"]')?.textContent;
    expect(said()).toBe("Looking around…");
    fail(new Refusal("404", "", { reason: "not_found", message: "No topic matched", exit_code: 1 }));
    await settled();
    expect(said()).toContain("No topic matched");
    await click(inside("Try again"));
    fail(new Refusal("no answer"));
    await settled();
    expect(said()).toBe("The server is not answering.");
    serve();
    await click(inside("Try again"));
    expect([said(), items(section("topic-around")).length]).toEqual([undefined, 3]);
  });

  it.each(["topic-0", "topic-1"])("a linked topic becomes the choice, with neither section open and the steps kept: %s", async (label) => {
    const { topics, router } = await at("table");
    serve();
    await click(inside("Look around"));
    await click(inside("2 steps"));
    await click(inside(label));
    expect([topics.settings.sel, chosen(), router.currentRoute.value.query]).toEqual([label, label, { sel: label }]);
    expect([topics.section, topics.reach, topics.settings.hops]).toEqual([null, "2", "2"]);
    expect(expanded()).toEqual(["false", "false"]);
  });

  it.each(["1 step", "another topic"])("drops the 2-step answer that comes after %s was chosen", async (next) => {
    const { topics } = await at("table");
    let late: () => void = () => {};
    serve((ask) => (ask.hops === "2" && ask.phrase === TWIN ? new Promise((done) => (late = () => done(rings(ask)))) : Promise.resolve({ ...rings(ask), rings: [{ hop: 1, topics: [{ label: STANDARDS }] }] })));
    await click(inside("Look around"));
    await click(inside("2 steps"));
    if (next === "1 step") await click(inside(next));
    else {
      topics.select(ANOMALY);
      await settled();
      topics.reach = "1";
      await click(inside("Look around"));
    }
    const shown = () => [...section("topic-around")!.querySelectorAll("li button")].map((found) => found.textContent);
    expect(shown()).toEqual([STANDARDS]);
    late();
    await settled();
    expect(shown()).toEqual([STANDARDS]);
    expect([topics.around.state, topics.around.value?.rings]).toEqual(["ready", [{ hop: 1, topics: [{ label: STANDARDS }] }]]);
  });

  it("keeps the steps apart from how far the pins reach", async () => {
    const { topics, fetched } = await at("graph", `&pin=${encodeURIComponent(ANOMALY)}`);
    await click(inside("Look around"));
    await click(inside("2 steps"));
    topics.settings.hops = "all";
    await settled();
    expect(topics.reach).toBe("2");
    expect(fetched.asks.filter((ask) => ask.hops).map((ask) => [ask.phrase, ask.hops])).toEqual([[ANOMALY, "2"], [TWIN, "1"], [TWIN, "2"], [ANOMALY, "all"]]);
  });

  it("keeps the buttons in view while the list scrolls", async () => {
    await at("table");
    const bar = () => popup()!.querySelector("[data-popup-actions]")!.classList;
    expect([...bar()]).toContain("sticky");
    resize(390);
    await settled();
    expect([...bar()]).not.toContain("sticky");
    expect([...bar()].some((name) => name.startsWith("[@media(min-height:") && name.endsWith(":sticky"))).toBe(true);
  });

  it("still offers Pin, theme or bridge, and papers on the graph below", async () => {
    const { topics } = await topicsAt("/corpus/topics/graph?sel=topic-0");
    await click(inside("Show papers"));
    const card = popup()!.querySelector("[data-topic-card]")!;
    const after = (found: Element) => section("topic-papers")!.compareDocumentPosition(found) & Node.DOCUMENT_POSITION_FOLLOWING;
    for (const found of [inside("Pin"), card.querySelector("#topic-brokerage")!, inside("Open papers as nodes"), card.querySelector("[data-terms]")!]) expect(after(found)).toBeTruthy();
    expect(card.querySelector("[data-terms]")!.textContent).toBe("twin, synthetic, sample, state, digital");
    await click(inside("Pin"));
    expect([topics.settings.pins, section("topic-papers") !== null]).toEqual([["topic-0"], true]);
  });

  it("offers no other view on the Path and Disagreements pages, which have none", async () => {
    const { router } = await at("path");
    expect(actions()).toEqual(["Show papers", "Look around"]);
    await switchTo("table");
    expect(actions()).toEqual(["Show papers", "Look around", "Open in graph"]);
    await router.push(`/corpus/topics/disagreements?sel=${encodeURIComponent(TWIN)}`);
    await settled();
    expect(actions()).toEqual(["Show papers", "Look around"]);
  });
});
