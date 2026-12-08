import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { unmountAll } from "./helpers";
import { button, click, groups, prepare, readout, settled, slide, switchTo, topicsAt } from "./topics-dom";
import { ANOMALY, FakeCy, last, STANDARDS, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async () => {
  const { FakeCy: Fake } = await import("./topics-fixture");
  return { default: (options: { style: unknown }) => new Fake(options) };
});

beforeEach(prepare);

function box(): HTMLInputElement {
  return document.querySelector("[data-topic-search] input") as HTMLInputElement;
}

async function typeIn(text: string) {
  box().value = text;
  box().dispatchEvent(new Event("input"));
  await settled();
}

async function press(key: string) {
  box().dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
  await settled();
}

function chips(): string[] {
  return [...document.querySelectorAll("[data-chip]")].map((chip) => chip.textContent?.trim() as string);
}

function ticked(): string[] {
  return [...document.querySelectorAll<HTMLInputElement>('[data-topic-row] input[type="checkbox"]')].filter((tick) => tick.checked).map((tick) => tick.closest("[data-topic-row]")!.getAttribute("data-label") as string);
}

function hops(): HTMLSelectElement {
  return document.querySelector("#topic-hops") as HTMLSelectElement;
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

async function chooseHops(value: string) {
  hops().value = value;
  hops().dispatchEvent(new Event("change"));
  await settled();
}
afterEach(() => unmountAll());

describe("every setting survives a move between the Table and the Graph from the menu", () => {
  it("keeps the Groups cut", async () => {
    await topicsAt();
    await slide(2);
    await switchTo("graph");
    expect(readout()).toBe("2");
    expect(last().ids()).toHaveLength(3);
    await slide(5);
    await switchTo("table");
    expect(readout()).toBe("5");
    expect(groups()).toHaveLength(5);
  });

  it("keeps the pins: ticked in the table, chips on the canvas, and back", async () => {
    await topicsAt();
    (document.querySelector(`[aria-label="Pin ${TWIN}"]`) as HTMLInputElement).click();
    await settled();
    await switchTo("graph");
    expect(chips()).toEqual([TWIN]);
    expect(last().classesOf(`t:${TWIN}`)).toContain("pinned");
    await typeIn("anomaly");
    await press("Enter");
    await click(document.querySelector(`[aria-label="Unpin ${TWIN}"]`) as HTMLElement);
    expect(chips()).toEqual([ANOMALY]);
    await switchTo("table");
    expect(ticked()).toEqual([ANOMALY]);
  });

  it("keeps the selected topic: chosen in the table, latched on the canvas, and back", async () => {
    await topicsAt();
    await click(button(TWIN, document.querySelector(`[data-topic-row][data-label="${TWIN}"]`)!));
    await switchTo("graph");
    expect(last().classesOf(`t:${TWIN}`)).toContain("selected");
    expect(document.querySelector("[data-topic-card] h3")?.textContent).toBe(TWIN);
    last().emit("tap", last().node(`t:${ANOMALY}`));
    await settled();
    await switchTo("table");
    expect(document.querySelector('[data-topic-row][aria-selected="true"]')?.getAttribute("data-label")).toBe(ANOMALY);
    expect(document.querySelector("[data-topic-card] h3")?.textContent).toBe(ANOMALY);
  });

  it("keeps the search text, typed in either view", async () => {
    await topicsAt();
    await typeIn("synthetic");
    await switchTo("graph");
    expect(box().value).toBe("synthetic");
    await typeIn("twin");
    await switchTo("table");
    expect(box().value).toBe("twin");
    expect(document.querySelectorAll("[data-topic-row]")).toHaveLength(3);
  });

  it("keeps the hops, chosen in either view", async () => {
    await topicsAt(`/corpus/topics/graph?pin=${encodeURIComponent(TWIN)}`);
    await chooseHops("1");
    await switchTo("table");
    expect(hops().value).toBe("1");
    await chooseHops("all");
    await switchTo("graph");
    expect(hops().value).toBe("all");
  });

  it("keeps the pins across the views, and leaves a path's answer in the Path view", async () => {
    const { router } = await topicsAt(`/corpus/topics/path?pin=${encodeURIComponent(TWIN)}&pin=${encodeURIComponent(STANDARDS)}`);
    await click(document.querySelector('[data-ask="path-semantic"]') as HTMLElement);
    expect(document.querySelector("[data-answer-card] h3")?.textContent).toBe("Path over semantic nearness");
    await switchTo("graph");
    expect(router.currentRoute.value.query).toEqual({ pin: [TWIN, STANDARDS] });
    expect(last().classesOf(`t:${STANDARDS}`)).not.toContain("path");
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
    const { topics } = await topicsAt();
    await click(document.querySelector('[data-sort="papers"]') as HTMLElement);
    await switchTo("graph");
    const cy = last();
    cy.viewport({ zoom: 2, pan: { x: 30, y: -10 } });
    cy.emit("viewport", cy, null);
    await switchTo("table");
    expect(document.querySelector('[data-sort="papers"]')?.closest("th")?.getAttribute("aria-sort")).toBe("ascending");
    expect(topics.viewport).toEqual({ zoom: 2, pan: { x: 30, y: -10 } });
    await switchTo("graph");
    expect(last()).not.toBe(cy);
    expect([last().zoom(), last().pan(), last().fitted]).toEqual([2, { x: 30, y: -10 }, 0]);
  });

  it("caps the zoom a fit gives a small graph", async () => {
    vi.spyOn(FakeCy.prototype, "fit").mockImplementation(function (this: FakeCy) {
      this.zoom(3);
    });
    await topicsAt("/corpus/topics/graph");
    expect(last().zoom()).toBe(1.25);
  });

  it("restores a selected group's members in the phone's sheet after a switch", async () => {
    const { topics } = await topicsAt("/corpus/topics/graph?groups=2", 375);
    last().emit("tap", last().node("g:topic-0 +1"));
    await switchTo("table");
    expect(topics.group).toBe("topic-0 +1");
    expect(document.querySelector('[data-pane="view"] [data-topic-details]')?.textContent).toContain("topic-0 +1");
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

