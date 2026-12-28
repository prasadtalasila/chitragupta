import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { unmountAll } from "./helpers";
import { button, chosen, click, groups, popup, prepare, readout, settled, slide, switchTo, topicsAt } from "./topics-dom";
import { ANOMALY, element, ids, last, made, STANDARDS, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async (original) => (await import("./topics-fixture")).headless(original));

beforeEach(prepare);

function box(): HTMLInputElement {
  return document.querySelector("[data-topic-search] input") as HTMLInputElement;
}

async function typeIn(text: string) {
  box().value = text;
  box().dispatchEvent(new Event("input"));
  await settled();
}

function chips(): string[] {
  return [...document.querySelectorAll("[data-around]")].map((chip) => chip.textContent?.trim() as string);
}

function ticked(): string[] {
  return [...document.querySelectorAll<HTMLInputElement>('[data-topic-row] input[type="checkbox"]')].filter((tick) => tick.checked).map((tick) => tick.closest("[data-topic-row]")!.getAttribute("data-label") as string);
}

function inflation(): HTMLInputElement {
  return document.querySelector("#topic-inflation") as HTMLInputElement;
}

async function inflate(value: string) {
  inflation().value = value;
  inflation().dispatchEvent(new Event("input"));
  inflation().dispatchEvent(new Event("change"));
  await settled();
}

afterEach(() => unmountAll());

describe("every setting survives a move between the Table and the Graph from the menu", () => {
  it("keeps the Groups cut", async () => {
    await topicsAt();
    await slide(2);
    await switchTo("graph");
    await click(button("Show groups"));
    expect(readout()).toBe("Groups: 2");
    expect(ids()).toHaveLength(3);
    await slide(5);
    await switchTo("table");
    expect(readout()).toBe("Groups: 5");
    expect(groups()).toHaveLength(5);
  });

  it("keeps the pins: ticked in the table, chips on the canvas, and back", async () => {
    await topicsAt();
    (document.querySelector(`[aria-label="Pin ${TWIN}"]`) as HTMLInputElement).click();
    await settled();
    await switchTo("graph");
    expect(chips()).toEqual([TWIN]);
    expect(element(`t:${TWIN}`).hasClass("chosen")).toBe(true);
    const around = document.querySelector('[role="combobox"][aria-label^="Around"]') as HTMLInputElement;
    around.value = "anomaly";
    around.dispatchEvent(new Event("input"));
    await settled();
    around.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    await settled();
    await click(document.querySelector(`[aria-label="Remove ${TWIN}"]`) as HTMLElement);
    expect(chips()).toEqual([ANOMALY]);
    await switchTo("table");
    expect(ticked()).toEqual([ANOMALY]);
  });

  it("keeps the selected topic: chosen in the table, marked on the canvas, and back", async () => {
    await topicsAt(`/corpus/topics/table?pin=${encodeURIComponent(STANDARDS)}`);
    await click(button(TWIN, document.querySelector(`[data-topic-row][data-label="${TWIN}"]`)!));
    await switchTo("graph");
    expect(element(`t:${TWIN}`).hasClass("selected")).toBe(true);
    expect(chosen()).toBe(TWIN);
    element(`t:${ANOMALY}`).emit("tap");
    await settled();
    await switchTo("table");
    expect(document.querySelector('[data-topic-row][aria-selected="true"]')?.getAttribute("data-label")).toBe(ANOMALY);
    expect(chosen()).toBe(ANOMALY);
  });

  it("keeps the search text of the table over a visit to the graph", async () => {
    await topicsAt();
    await typeIn("twin");
    await switchTo("graph");
    expect(box()).toBeNull();
    await switchTo("table");
    expect(box().value).toBe("twin");
    expect(document.querySelectorAll("[data-topic-row]")).toHaveLength(3);
  });

  it("keeps the pins across the views, and leaves a path's answer in the Path view", async () => {
    const { router } = await topicsAt(`/corpus/topics/path?pin=${encodeURIComponent(TWIN)}&pin=${encodeURIComponent(STANDARDS)}`);
    await click(document.querySelector('[data-ask="path-semantic"]') as HTMLElement);
    expect(document.querySelector("[data-answer-card] h3")?.textContent).toBe("Path over semantic nearness");
    await switchTo("graph");
    expect(router.currentRoute.value.query).toEqual({ pin: [TWIN, STANDARDS] });
    expect(element(`t:${STANDARDS}`).hasClass("path")).toBe(false);
    await switchTo("path");
    expect(document.querySelectorAll("[data-pair-row] [data-chip]")).toHaveLength(2);
    await click(document.querySelector('[data-ask="why"]') as HTMLElement);
    expect(document.querySelector("[data-answer-card] h3")?.textContent).toBe("Why no edge?");
    expect(document.querySelector('[data-ask="why"]')?.getAttribute("aria-pressed")).toBe("true");
  });

  it("keeps the grid's inflation across the views", async () => {
    await topicsAt("/corpus/topics/disagreements");
    await inflate("1.5");
    await switchTo("table");
    expect(document.querySelector("[data-answer-card]")).toBeNull();
    await switchTo("disagreements");
    expect(inflation().value).toBe("1.5");
    expect(document.querySelector("[data-answer-card]")?.textContent).toContain("at inflation 1.5");
  });

  it("keeps the table's sort and the canvas's zoom and pan, each in its own view", async () => {
    const { topics } = await topicsAt(`/corpus/topics/table?pin=${encodeURIComponent(TWIN)}`);
    await click(document.querySelector('[data-sort="papers"]') as HTMLElement);
    await switchTo("graph");
    const cy = last();
    cy.viewport({ zoom: 2, pan: { x: 30, y: -10 } });
    await switchTo("table");
    expect(document.querySelector('[data-sort="papers"]')?.closest("th")?.getAttribute("aria-sort")).toBe("ascending");
    expect(topics.viewport).toMatchObject({ zoom: 2, pan: { x: 30, y: -10 } });
    await switchTo("graph");
    expect(made).toHaveLength(2);
    expect([last().zoom(), last().pan()]).toEqual([2, { x: 30, y: -10 }]);
    topics.togglePin(ANOMALY);
    await settled();
    await switchTo("table");
    topics.togglePin(ANOMALY);
    topics.setFamily("semantic", false);
    await settled();
    await switchTo("graph");
    expect(last().zoom()).toBe(1.25);
  });

  it("keeps a chosen group's popup on a phone after a switch, with nothing to open in the table", async () => {
    const { topics } = await topicsAt("/corpus/topics/graph?groups=2&grouped=1", 375);
    element("g:topic-0 +1").emit("tap");
    await switchTo("table");
    expect(topics.group).toBe("topic-0 +1");
    expect(chosen()).toBe("topic-0 +1");
    expect(button("Open group", popup()!)).toBeUndefined();
  });

  it("opens a shared link in either view with its settings, and a bare link with the defaults", async () => {
    const { topics, router } = await topicsAt("/corpus/topics/graph?groups=2&q=twin");
    expect(topics.settings).toMatchObject({ groups: 2, q: "twin" });
    await router.push("/corpus/topics/table");
    await settled();
    expect(topics.settings).toMatchObject({ groups: 8, q: "" });
    topics.setGroups(3);
    await settled();
    expect(router.currentRoute.value.fullPath).toBe("/corpus/topics/table?groups=3");
  });
});

