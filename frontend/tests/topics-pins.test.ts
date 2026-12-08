import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import type { DiscoverTopic } from "@/api/generated/corpus/discover";
import * as topicsApi from "@/api/topics";
import { useTopicsStore } from "@/stores/topics";

import { unmountAll } from "./helpers";
import { button, click, prepare, settled, topicsAt } from "./topics-dom";
import { ANOMALY, answerFor, DATA, GRAPH, last, STANDARDS, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async () => {
  const { FakeCy: Fake } = await import("./topics-fixture");
  return { default: (options: { style: unknown }) => new Fake(options) };
});

beforeEach(prepare);
afterEach(() => unmountAll());

function box(): HTMLInputElement {
  return document.querySelector("[data-topic-search] input") as HTMLInputElement;
}

async function type(text: string) {
  box().value = text;
  box().dispatchEvent(new Event("input"));
  await settled();
}

async function key(name: string, target: HTMLElement = box()) {
  target.dispatchEvent(new KeyboardEvent("keydown", { key: name, bubbles: true }));
  await settled();
}

function offered(): string[] {
  return [...document.querySelectorAll('#topic-suggestions [role="option"]')].map((item) => item.textContent?.trim() as string);
}

function chips(): string[] {
  return [...document.querySelectorAll("[data-chip]")].map((chip) => chip.textContent?.trim() as string);
}

function card(): HTMLElement {
  return document.querySelector("[data-topic-card]") as HTMLElement;
}

describe("searching and pinning on the graph", () => {
  it("offers drawn topics by label or term, moves with the arrows and pins on Enter", async () => {
    const { topics } = await topicsAt("/corpus/topics/graph");
    await key("ArrowDown");
    await type("synthetic");
    expect(offered()).toEqual(["topic-0", "topic-1"]);
    expect(box().getAttribute("aria-expanded")).toBe("true");
    await key("ArrowDown");
    expect(box().getAttribute("aria-activedescendant")).toBe("topic-suggestion-1");
    await key("ArrowUp");
    await key("ArrowUp");
    await key("Enter");
    expect([topics.settings.pins, topics.settings.q, chips()]).toEqual([["topic-1"], "", ["topic-1"]]);
    await type("topic");
    expect(offered()).toEqual(["topic-0"]);
    (document.querySelector('[role="option"]') as HTMLElement).dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settled();
    expect(chips()).toEqual(["topic-1", "topic-0"]);
    expect(document.querySelector("[data-pair-row]")?.textContent).toContain("Two pinned:");
  });

  it("pins nothing on Enter with no match, and closes the list when the box loses focus", async () => {
    const { topics } = await topicsAt("/corpus/topics/graph");
    await type("zzz");
    await key("Enter");
    await type("twin");
    box().dispatchEvent(new FocusEvent("blur"));
    await settled();
    expect([topics.settings.pins, offered()]).toEqual([[], []]);
  });

  it("closes the list on Esc, clears the box on the next, then lets go of the latch, never a pin", async () => {
    const { topics } = await topicsAt(`/corpus/topics/graph?pin=${encodeURIComponent(TWIN)}&sel=${encodeURIComponent(ANOMALY)}`);
    await type("topic");
    await key("Escape");
    expect([offered(), topics.settings.q, topics.settings.sel]).toEqual([[], "topic", ANOMALY]);
    await key("Escape");
    expect([topics.settings.q, topics.settings.sel]).toEqual(["", ANOMALY]);
    await key("Escape");
    expect([topics.settings.sel, topics.settings.pins]).toEqual([null, [TWIN]]);
  });

  it("unpins from a chip, and asks each pin's rings again when the hops change", async () => {
    const { topics, fetched } = await topicsAt(`/corpus/topics/graph?pin=${encodeURIComponent(TWIN)}&pin=${encodeURIComponent(ANOMALY)}`);
    expect(fetched.asks).toEqual(expect.arrayContaining([{ phrase: TWIN, hops: "2", family: undefined, origins: undefined }]));
    const hops = document.querySelector("#topic-hops") as HTMLSelectElement;
    hops.value = "all";
    hops.dispatchEvent(new Event("change"));
    await settled();
    expect(fetched.asks.at(-1)).toEqual({ phrase: ANOMALY, hops: "all", family: undefined, origins: undefined });
    expect(last().layouts.at(-1)).toBe("concentric");
    await click(document.querySelector(`[aria-label="Unpin ${TWIN}"]`) as HTMLElement);
    expect(topics.settings.pins).toEqual([ANOMALY]);
    await click(document.querySelector(`[aria-label="Unpin ${ANOMALY}"]`) as HTMLElement);
    expect(document.querySelector("[data-pair-row]")).toBeNull();
  });

  it("restyles in place when only a mark changes, and previews a hovered topic's neighbourhood", async () => {
    await topicsAt("/corpus/topics/graph?groups=5");
    const cy = last();
    cy.emit("tap", cy.node(`t:${TWIN}`));
    await settled();
    expect(cy.layouts).toEqual(["circle", "cose"]);
    expect(cy.classesOf(`t:${TWIN}`)).toBe("seed selected");
    cy.emit("mouseover", cy.node("t:topic-0"));
    await settled();
    expect(cy.classesOf("t:topic-0")).toBe("emergent");
    expect(cy.classesOf(`t:${TWIN}`)).toBe("seed selected");
    cy.emit("mouseout", cy.node("t:topic-0"));
    await settled();
    expect(cy.layouts).toHaveLength(2);
  });
});

describe("pinning and filtering in the table", () => {
  it("filters rows by label or term, pins the first on Enter and by its tick, and shows each row's hop", async () => {
    const { topics } = await topicsAt();
    await type("synthetic");
    expect([...document.querySelectorAll("[data-topic-row]")].map((row) => row.getAttribute("data-label"))).toEqual(["topic-0", "topic-1"]);
    expect(document.querySelector("#topic-suggestions")).toBeNull();
    await key("Enter");
    expect(topics.settings.pins).toEqual(["topic-0"]);
    const tick = document.querySelector(`[aria-label="Pin ${TWIN}"]`) as HTMLInputElement;
    tick.click();
    await settled();
    expect(topics.settings.pins).toEqual(["topic-0", TWIN]);
    const hop = (label: string) => document.querySelector(`[data-topic-row][data-label="${label}"] [data-hop]`)?.textContent;
    expect([hop(TWIN), hop(ANOMALY), hop("topic-1")]).toEqual(["pinned", "1", "1"]);
    tick.click();
    await settled();
    expect(topics.settings.pins).toEqual(["topic-0"]);
  });

  it("marks a topic no pin reached with a dash", async () => {
    topicsServer();
    vi.spyOn(topicsApi, "discover").mockImplementation((ask) => Promise.resolve(ask.hops ? { ...DATA.hops[TWIN]!, rings: [] } : answerFor(ask)));
    await topicsAt(`/corpus/topics/table?pin=${encodeURIComponent(TWIN)}`, 1440, () => ({ asks: [] }) as never);
    expect(document.querySelector(`[data-topic-row][data-label="${ANOMALY}"] [data-hop]`)?.textContent).toBe("—");
  });
});

describe("the chosen topic in Details", () => {
  it("shows the core's topic view: papers linking to the reader, brokerage with its reading, linked topics", async () => {
    const { topics } = await topicsAt(`/corpus/topics/table?sel=${encodeURIComponent(TWIN)}`);
    expect(card().querySelector("h3")?.textContent).toBe(TWIN);
    expect(card().textContent).toContain("seed · 5 papers");
    expect(card().querySelector('[data-brokerage="semantic"]')?.textContent).toContain("Semantically near: reads as a theme");
    expect(card().querySelector('[data-brokerage="overlap"]')?.textContent).toContain("ego density—");
    const links = [...card().querySelectorAll("a")].map((link) => link.getAttribute("href"));
    expect(links).toContain("#/paper/sample_dt_factory_2022");
    await click(button("Pin", card()));
    expect(topics.settings.pins).toEqual([TWIN]);
    await click(button("Unpin", card()));
    await click(button(STANDARDS, card()));
    expect(topics.settings.sel).toBe(STANDARDS);
  });

  it("shows terms, a note, shared-paper links, and says when a topic has no links or no stored brokerage", async () => {
    const view = DATA.topic["topic-0"] as DiscoverTopic;
    const shaped: DiscoverTopic = {
      ...view,
      note: "a note from the core",
      brokerage: undefined,
      linked: { overlap: [{ label: TWIN, jaccard: 0.25, overlap_coeff: 0.5, shared: ["sample_dt_factory_2022"] }], semantic: [] },
    };
    topicsServer();
    vi.spyOn(topicsApi, "discover").mockImplementation((ask) => Promise.resolve(ask.phrase ? shaped : answerFor(ask)));
    await topicsAt("/corpus/topics/table?sel=topic-0", 1440, () => ({ asks: [] }) as never);
    expect(card().textContent).toContain("synthetic");
    expect(card().textContent).toContain("a note from the core");
    expect(card().textContent).toContain("shares 1 paper (Jaccard 0.25)");
    expect(card().querySelector("[data-brokerage]")).toBeNull();
    await click(button(TWIN, card()));
    expect(useTopicsStore().settings.sel).toBe(TWIN);
    vi.spyOn(topicsApi, "discover").mockImplementation((ask) =>
      Promise.resolve(ask.phrase ? { ...shaped, linked: { overlap: [{ ...shaped.linked.overlap[0]!, shared: ["a", "b"] }], semantic: [] } } : answerFor(ask)),
    );
    unmountAll();
    const { topics } = await topicsAt("/corpus/topics/table?sel=topic-1", 1440, () => ({ asks: [] }) as never);
    expect(card().textContent).toContain("shares 2 papers");
    vi.spyOn(topicsApi, "discover").mockImplementation((ask) => Promise.resolve(ask.phrase ? { ...shaped, linked: { overlap: [], semantic: [] } } : answerFor(ask)));
    topics.select(ANOMALY);
    await settled();
    expect(card().textContent).toContain("None in either family.");
  });

  it("reads the role from the graph only where the graph has it", async () => {
    const plain = { ...GRAPH, topics: GRAPH.topics.map((topic) => ({ ...topic, roles: undefined })) };
    await topicsAt(`/corpus/topics/table?sel=${encodeURIComponent(TWIN)}`, 1440, () => topicsServer(() => Promise.resolve(plain)));
    expect(card().querySelector('[data-brokerage="semantic"] dt')?.textContent).toBe("Semantically near");
  });

  it("says while it reads the topic, and why it could not", async () => {
    topicsServer();
    let fail: (error: Error) => void = () => {};
    vi.spyOn(topicsApi, "discover").mockImplementation((ask) => (ask.phrase ? new Promise((_, reject) => (fail = reject)) : Promise.resolve(answerFor(ask))));
    const { topics } = await topicsAt(`/corpus/topics/table?sel=${encodeURIComponent(TWIN)}`, 1440, () => ({ asks: [] }) as never);
    const details = () => document.querySelector("[data-topic-details]")?.textContent;
    expect(details()).toContain(`Reading ${TWIN}`);
    fail(new Refusal("404", "", { reason: "not_found", message: "No topic matched", exit_code: 1 }));
    await settled();
    expect(details()).toContain("No topic matched");
    vi.spyOn(topicsApi, "discover").mockRejectedValue(new Refusal("no answer"));
    topics.select(ANOMALY);
    await settled();
    expect(details()).toContain("The server is not answering.");
  });
});
