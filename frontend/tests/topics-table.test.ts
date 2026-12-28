import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { aroundRows } from "@/topics/rows";

import { unmountAll } from "./helpers";
import { button, click, groups, prepare, rows, settled, topicsAt } from "./topics-dom";
import { ANOMALY, answerFor, aroundOf, GRAPH, STANDARDS, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async (original) => (await import("./topics-fixture")).headless(original));

beforeEach(prepare);
afterEach(() => unmountAll());

const box = () => document.querySelector("[data-topic-search] input") as HTMLInputElement;
const offered = () => [...document.querySelectorAll('#topic-suggestions [role="option"]')].map((item) => item.textContent?.trim());
const step = (label: string) => document.querySelector(`[data-topic-row][data-label="${label}"] [data-step]`)?.textContent;

async function type(text: string) {
  box().value = text;
  box().dispatchEvent(new Event("input"));
  await settled();
}

async function key(name: string) {
  box().dispatchEvent(new KeyboardEvent("keydown", { key: name, bubbles: true }));
  await settled();
}

describe("the topics table around a choice", () => {
  it("lists the topics within the steps alone, with how far each is, and all of them without a choice", async () => {
    const near = [ANOMALY, TWIN].map((label, index) => ({ label, step: 1 - index, shared: 0 }));
    const { topics } = await topicsAt(`/corpus/topics/table?pin=${encodeURIComponent(TWIN)}`, 1440, () => {
      const server = topicsServer();
      server.asked.mockImplementation((ask) => Promise.resolve(ask.around ? { ...aroundOf(ask), topics: near, total: 2 } : answerFor(ask)));
      return server;
    });
    expect(rows()).toEqual([TWIN, ANOMALY]);
    expect([step(TWIN), step(ANOMALY)]).toEqual(["pinned", "1"]);
    expect(document.querySelector("[data-topic-toolbar]")!.textContent).toContain("2 of 5 topics");
    topics.togglePin(TWIN);
    await settled();
    expect(rows()).toHaveLength(5);
    expect(step(TWIN)).toBeUndefined();
  });

  it("heads the list with a chosen topic the filters took out of the groups", async () => {
    await topicsAt(`/corpus/topics/table?pin=${encodeURIComponent(ANOMALY)}&papers=3`, 1440, () => {
      const server = topicsServer();
      server.asked.mockImplementation((ask) => Promise.resolve(ask.groups ? { ...answerFor(ask), groups: [{ label: "the rest", members: [TWIN, STANDARDS, "topic-0"] }] } as never : answerFor(ask)));
      return server;
    });
    expect(groups()).toEqual(["Chosen, outside the filters", "the rest"]);
    expect(rows()[0]).toBe(ANOMALY);
  });

  it("takes the rows from the whole graph, since a chosen topic may be filtered out of the other", () => {
    const cut = [{ label: "all", members: [TWIN, ANOMALY] }];
    expect(aroundRows(GRAPH, cut, [TWIN])).toEqual({ graph: { ...GRAPH, topics: GRAPH.topics.filter((topic) => topic.label === TWIN) }, groups: cut });
  });

  it("opens the popup for a topic shown on it that the choice leaves out", async () => {
    const { topics } = await topicsAt(`/corpus/topics/table?pin=${encodeURIComponent(TWIN)}&edges=overlap&sel=topic-0&show=row`);
    expect(rows()).toEqual([TWIN]);
    expect(topics.settings.sel).toBe("topic-0");
  });

  it("filters rows by label or term, and pins the first on Enter and by its tick", async () => {
    const { topics } = await topicsAt();
    await type("synthetic");
    expect(rows()).toEqual(["topic-0", "topic-1"]);
    expect(document.querySelector("#topic-suggestions")).toBeNull();
    await key("Enter");
    expect(topics.settings.pins).toEqual(["topic-0"]);
    const tick = document.querySelector(`[aria-label="Pin ${TWIN}"]`) as HTMLInputElement;
    tick.click();
    await settled();
    expect(topics.settings.pins).toEqual(["topic-0", TWIN]);
  });
});

describe("the search of the Path view", () => {
  it("offers topics by label or term, moves with the arrows and pins on Enter or a press", async () => {
    const { topics } = await topicsAt("/corpus/topics/path");
    await type("topic");
    expect(offered()).toEqual(["topic-0", "topic-1"]);
    await key("ArrowDown");
    await key("ArrowDown");
    await key("ArrowUp");
    await key("Enter");
    expect([topics.settings.pins, box().value]).toEqual([["topic-1"], ""]);
    await type("topic");
    document.querySelector('#topic-suggestions [role="option"]')!.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true }));
    await settled();
    expect(topics.settings.pins).toEqual(["topic-1", "topic-0"]);
    expect(document.querySelector("[data-pair-row]")?.textContent).toContain("Two pinned:");
    await click(document.querySelector('[aria-label="Unpin topic-1"]') as HTMLElement);
    expect(topics.settings.pins).toEqual(["topic-0"]);
  });

  it("pins nothing on Enter with no match, and closes the list on Esc and when the box loses focus", async () => {
    const { topics } = await topicsAt("/corpus/topics/path");
    await key("Enter");
    await type("zzz");
    await key("ArrowDown");
    await key("Enter");
    await type("twin");
    box().dispatchEvent(new FocusEvent("blur"));
    await settled();
    expect([topics.settings.pins, offered()]).toEqual([[], []]);
    await type("topic");
    await key("Escape");
    expect([offered(), topics.settings.q]).toEqual([[], "topic"]);
    await key("Escape");
    expect(topics.settings.q).toBe("");
  });

  it("shows a topic pressed in the table's row", async () => {
    const { topics } = await topicsAt();
    await click(button(TWIN, document.querySelector(`[data-topic-row][data-label="${TWIN}"]`)!));
    expect(topics.settings.sel).toBe(TWIN);
  });
});
